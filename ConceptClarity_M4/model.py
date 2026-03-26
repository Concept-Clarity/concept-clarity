import json
import re
import random
from urllib import error, parse, request

model_name = "google/mt5-base"

tokenizer = None
model = None
model_error = None

REQUEST_TIMEOUT_SECONDS = 6

# Languages that primarily use Latin script and should not have Latin text stripped.
LATIN_SCRIPT_LANGS = {"en", "es", "fr", "de", "it", "pt"}

# Standard sets for term detection
BIOLOGY_KEYWORDS = ["cell", "dna", "gene", "protein", "organism", "bio", "உயிரியல்", "செல்கள்", "உயிரினம்", "மரபணு", "தாவர"]
PHYSICS_KEYWORDS = ["force", "energy", "gravity", "motion", "mass", "phys", "இயற்பியல்", "விசை", "ஆற்றல்", "திசைவேகம்", "விதி", "ஈர்ப்பு"]
CHEMISTRY_KEYWORDS = ["reaction", "molecule", "atom", "chemical", "catalyst", "வேதி", "மூலக்கூறு", "அணு", "தனிமம்", "கரைசல்"]

PREFERRED_RELATED_TERMS = {
    "dna": ["Gene", "Chromosome"],
    "rna": ["mRNA", "Protein synthesis"],
    "catalyst": ["Activation energy", "Reaction rate"],
    "catalysis": ["Activation energy", "Reaction rate"],
    "organism": ["Cell", "Species"],
    "photosynthesis": ["Chlorophyll", "Glucose"],
    "osmosis": ["Diffusion", "Semipermeable membrane"],
    "diffusion": ["Concentration gradient", "Kinetic energy"],
    "ecosystem": ["Biodiversity", "Food web"],
}

PREFERRED_EXAMPLES = {
    "dna": "Think of DNA like a gigantic blueprint or an instruction manual for a complex Lego set. In real life, forensic scientists use this 'manual' to solve mysteries by matching tiny biological clues to specific individuals.",
    "rna": "If DNA is the master blueprint, RNA is like a photocopied instruction sheet that workers take to the construction site. It carries specific orders to the 'protein factories' in your cell.",
    "photosynthesis": "Think of photosynthesis like a solar-powered kitchen inside a leaf. Plants take sunlight, water, and carbon dioxide, and 'cook' them into glucose (sugar) which is their food.",
    "osmosis": "Imagine a screen door that lets air through but keeps bugs out. Osmosis is like water trying to balance itself through a similar 'screen' (a membrane).",
    "diffusion": "Diffusion is like when someone opens a bottle of perfume in a room; slowly, the scent spreads out. In your body, oxygen moves from your lungs into your blood this way.",
    "catalyst": "Think of a catalyst like a GPS for a road trip. It doesn't drive the car, but it makes the journey much faster. In cars, catalytic converters speed up the removal of toxic gases.",
    "gravity": "Gravity is like an invisible elastic band that connects everything. It keeps your feet on the ground and reachable out into space to keep the Moon in orbit.",
}

REAL_LIFE_TEMPLATES = {
    "es": {
        "bio": "Piensa en {term} como una parte clave de los seres vivos; médicos y científicos lo estudian en la vida real.",
        "chem": "Piensa en {term} como un ingrediente clave en la industria; se usa para acelerar o mejorar procesos químicos reales.",
        "phys": "Piensa en {term} como una regla invisible de la naturaleza; ingenieros lo usan para construir estructuras seguras.",
        "fallback": "Piensa en {term} como una pieza del rompecabezas de la ciencia que ayuda a explicar el mundo real."
    },
    "fr": {
        "bio": "Pensez à {term} comme une partie essentielle du vivant ; médecins et scientifiques l’étudient au quotidien.",
        "chem": "Pensez à {term} comme un ingrédient clé en industrie ; il aide à accélérer ou améliorer des procédés chimiques.",
        "phys": "Pensez à {term} comme une règle invisible de la nature ; les ingénieurs l’utilisent pour construire en sécurité.",
        "fallback": "Pensez à {term} comme une pièce du puzzle scientifique qui aide à comprendre le monde réel."
    },
    "de": {
        "bio": "Denke an {term} als einen wichtigen Teil von Lebewesen; Ärztinnen und Wissenschaftler untersuchen das im Alltag.",
        "chem": "Denke an {term} als einen Schlüsselbestandteil in der Industrie; es beschleunigt oder verbessert chemische Prozesse.",
        "phys": "Denke an {term} als unsichtbare Regel der Natur; Ingenieure nutzen es für sichere Bauwerke.",
        "fallback": "Denke an {term} als ein Puzzleteil der Wissenschaft, das hilft, die reale Welt zu erklären."
    },
    "it": {
        "bio": "Pensa a {term} come a una parte fondamentale dei viventi; medici e scienziati lo studiano nella realtà.",
        "chem": "Pensa a {term} come a un ingrediente chiave nell’industria; aiuta a migliorare o accelerare processi chimici.",
        "phys": "Pensa a {term} come a una regola invisibile della natura; gli ingegneri lo usano per costruire in sicurezza.",
        "fallback": "Pensa a {term} come a un pezzo del puzzle scientifico che aiuta a spiegare il mondo reale."
    },
    "pt": {
        "bio": "Pense em {term} como uma parte essencial dos seres vivos; médicos e cientistas o estudam na vida real.",
        "chem": "Pense em {term} como um ingrediente-chave na indústria; ele melhora ou acelera processos químicos.",
        "phys": "Pense em {term} como uma regra invisível da natureza; engenheiros o usam para construir com segurança.",
        "fallback": "Pense em {term} como uma peça do quebra-cabeça da ciência que explica o mundo real."
    },
    "ru": {
        "bio": "Представьте {term} как важную часть живых организмов; врачи и учёные изучают это в реальной жизни.",
        "chem": "Представьте {term} как ключевой ингредиент в промышленности; он ускоряет или улучшает химические процессы.",
        "phys": "Представьте {term} как невидимое правило природы; инженеры используют его при безопасном строительстве.",
        "fallback": "Представьте {term} как часть научной головоломки, помогающую понять реальный мир."
    },
    "zh": {
        "bio": "把 {term} 看作生命体的重要组成部分；医生和科学家在现实中研究它。",
        "chem": "把 {term} 看作工业中的关键因素；它能加速或改进化学过程。",
        "phys": "把 {term} 看作自然界的隐形规则；工程师用它来安全建造。",
        "fallback": "把 {term} 看作科学拼图的一块，帮助解释真实世界。"
    },
    "ja": {
        "bio": "{term} は生命の重要な要素だと考えてください。医師や研究者が実生活で研究しています。",
        "chem": "{term} は産業での重要な要素だと考えてください。化学プロセスを速めたり改善します。",
        "phys": "{term} は自然の見えないルールだと考えてください。安全な構造物の設計に使われます。",
        "fallback": "{term} は科学のパズルの一片で、現実世界の理解に役立ちます。"
    },
    "ko": {
        "bio": "{term} 를 생명체의 중요한 부분으로 생각해 보세요. 의사와 과학자들이 현실에서 연구합니다.",
        "chem": "{term} 를 산업의 핵심 요소로 생각해 보세요. 화학 공정을 더 빠르고 효율적으로 만듭니다.",
        "phys": "{term} 를 자연의 보이지 않는 규칙으로 생각해 보세요. 엔지니어가 안전한 구조물을 설계할 때 사용합니다.",
        "fallback": "{term} 는 과학 퍼즐의 한 조각으로, 현실 세계를 이해하는 데 도움을 줍니다."
    },
    "hi": {
        "bio": "{term} को जीवित चीज़ों का एक अहम हिस्सा मानिए; डॉक्टर और वैज्ञानिक इसे वास्तविक जीवन में अध्ययन करते हैं।",
        "chem": "{term} को उद्योग में एक महत्वपूर्ण घटक मानिए; यह रासायनिक प्रक्रियाओं को तेज़ या बेहतर बनाता है।",
        "phys": "{term} को प्रकृति का अदृश्य नियम मानिए; इंजीनियर इसे सुरक्षित निर्माण में उपयोग करते हैं।",
        "fallback": "{term} विज्ञान की पहेली का एक टुकड़ा है जो वास्तविक दुनिया को समझने में मदद करता है।"
    },
    "bn": {
        "bio": "{term} কে জীবের একটি গুরুত্বপূর্ণ অংশ ভাবুন; চিকিৎসক ও বিজ্ঞানীরা বাস্তব জীবনে এটি অধ্যয়ন করেন।",
        "chem": "{term} কে শিল্পের একটি গুরুত্বপূর্ণ উপাদান ভাবুন; এটি রাসায়নিক প্রক্রিয়া দ্রুত বা উন্নত করে।",
        "phys": "{term} কে প্রকৃতির অদৃশ্য নিয়ম ভাবুন; প্রকৌশলীরা এটি নিরাপদ নির্মাণে ব্যবহার করেন।",
        "fallback": "{term} বিজ্ঞান-পাজলের একটি অংশ, যা বাস্তব বিশ্ব বুঝতে সাহায্য করে।"
    },
    "te": {
        "bio": "{term} ను జీవుల ముఖ్య భాగంగా భావించండి; వైద్యులు, శాస్త్రవేత్తలు దీన్ని నిజ జీవితంలో అధ్యయనం చేస్తారు.",
        "chem": "{term} ను పరిశ్రమలో కీలక అంశంగా భావించండి; ఇది రసాయన ప్రక్రియలను వేగవంతం లేదా మెరుగుపరుస్తుంది.",
        "phys": "{term} ను ప్రకృతి యొక్క కనిపించని నియమంగా భావించండి; ఇంజినీర్లు దీన్ని సురక్షిత నిర్మాణంలో ఉపయోగిస్తారు.",
        "fallback": "{term} శాస్త్రీయ పజిల్‌లోని ఒక భాగం, ఇది నిజ ప్రపంచాన్ని అర్థం చేసుకోవడంలో సహాయపడుతుంది."
    },
    "mr": {
        "bio": "{term} ला सजीवांचा महत्त्वाचा भाग समजा; डॉक्टर आणि शास्त्रज्ञ प्रत्यक्ष जीवनात याचा अभ्यास करतात.",
        "chem": "{term} ला उद्योगातील महत्त्वाचा घटक समजा; तो रासायनिक प्रक्रिया जलद किंवा सुधारतो.",
        "phys": "{term} ला निसर्गाचा अदृश्य नियम समजा; अभियंते सुरक्षित बांधकामासाठी याचा वापर करतात.",
        "fallback": "{term} हे विज्ञानाच्या कोड्यातील एक तुकडा आहे जो प्रत्यक्ष जग समजायला मदत करतो."
    },
    "ta": {
        "bio": "{term} என்பதை உயிரினங்களின் ஒரு முக்கிய பகுதியாக நினைத்துப் பாருங்கள்; மருத்தவர்கள் மற்றும் விஞ்ஞானிகள் இதை நடைமுறையில் ஆய்வு செய்கிறார்கள்.",
        "chem": "{term} என்பதை தொழில்துறையின் முக்கிய கூறாக நினைத்துப் பாருங்கள்; இது வேதியியல் செயல்முறைகளை வேகப்படுத்த அல்லது மேம்படுத்த உதவுகிறது.",
        "phys": "{term} என்பதை இயற்கையின் காணாத விதியாக நினைத்துப் பாருங்கள்; பொறியாளர்கள் பாதுகாப்பான கட்டிடங்களை அமைக்க இதைப் பயன்படுத்துகிறார்கள்.",
        "fallback": "{term} என்பது அறிவியலின் புதிரில் ஒரு துணுக்கு; இது நிஜ உலகை புரிந்துகொள்ள உதவுகிறது."
    },
    "ur": {
        "bio": "{term} کو جانداروں کا ایک اہم حصہ سمجھیں؛ ڈاکٹر اور سائنس دان اسے حقیقی زندگی میں پڑھتے ہیں۔",
        "chem": "{term} کو صنعت میں ایک اہم جز سمجھیں؛ یہ کیمیائی عمل کو تیز یا بہتر بناتا ہے۔",
        "phys": "{term} کو فطرت کا ایک پوشیدہ قانون سمجھیں؛ انجینئر اسے محفوظ تعمیرات میں استعمال کرتے ہیں۔",
        "fallback": "{term} سائنس کے پزل کا ایک حصہ ہے جو حقیقی دنیا کو سمجھنے میں مدد دیتا ہے۔"
    },
    "gu": {
        "bio": "{term} ને જીવંત જીવોના મહત્વના ભાગ તરીકે વિચારો; ડોક્ટરો અને વૈજ્ઞાનિકો તેને વાસ્તવિક જીવનમાં અભ્યાસ કરે છે.",
        "chem": "{term} ને ઉદ્યોગમાં મુખ્ય ઘટક તરીકે વિચારો; તે રસાયણિક પ્રક્રિયાઓને ઝડપી કે વધુ અસરકારક બનાવે છે.",
        "phys": "{term} ને પ્રકૃતિના અદૃશ્ય નિયમ તરીકે વિચારો; ઇજનેરો સુરક્ષિત નિર્માણ માટે તેનો ઉપયોગ કરે છે.",
        "fallback": "{term} વિજ્ઞાનની પઝલનો એક ભાગ છે, જે વાસ્તવિક દુનિયા સમજવામાં મદદ કરે છે."
    },
    "kn": {
        "bio": "{term} ಅನ್ನು ಜೀವಿಗಳ ಪ್ರಮುಖ ಭಾಗವೆಂದು ಭಾವಿಸಿ; ವೈದ್ಯರು ಮತ್ತು ವಿಜ್ಞಾನಿಗಳು ಇದನ್ನು ನಿಜ ಜೀವನದಲ್ಲಿ ಅಧ್ಯಯನ ಮಾಡುತ್ತಾರೆ.",
        "chem": "{term} ಅನ್ನು ಕೈಗಾರಿಕೆಯಲ್ಲಿ ಪ್ರಮುಖ ಅಂಶವೆಂದು ಭಾವಿಸಿ; ಇದು ರಸಾಯನಿಕ ಪ್ರಕ್ರಿಯೆಗಳನ್ನು ವೇಗಗೊಳಿಸುತ್ತದೆ ಅಥವಾ ಸುಧಾರಿಸುತ್ತದೆ.",
        "phys": "{term} ಅನ್ನು ಪ್ರಕೃತಿಯ ಕಾಣದ ನಿಯಮವೆಂದು ಭಾವಿಸಿ; ಇಂಜಿನಿಯರ್‌ಗಳು ಸುರಕ್ಷಿತ ನಿರ್ಮಾಣಕ್ಕೆ ಬಳಸುತ್ತಾರೆ.",
        "fallback": "{term} ವಿಜ್ಞಾನ ಪಜಲ್‌ನ ಒಂದು ತುಣುಕು, ಇದು ನಿಜ ಜಗತ್ತನ್ನು ಅರ್ಥಮಾಡಿಕೊಳ್ಳಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ."
    },
    "or": {
        "bio": "{term} କୁ ଜୀବଜଗତର ଗୁରୁତ୍ୱପୂର୍ଣ୍ଣ ଅଂଶ ଭାବନ୍ତୁ; ଡାକ୍ତର ଓ ବୈଜ୍ଞାନିକମାନେ ଏହାକୁ ବାସ୍ତବ ଜୀବନରେ ଅଧ୍ୟୟନ କରନ୍ତି।",
        "chem": "{term} କୁ ଶିଳ୍ପର ମୁଖ୍ୟ ଉପାଦାନ ଭାବନ୍ତୁ; ଏହା ରାସାୟନିକ ପ୍ରକ୍ରିୟାକୁ ଶୀଘ୍ର କିମ୍ବା ଉନ୍ନତ କରେ।",
        "phys": "{term} କୁ ପ୍ରକୃତିର ଅଦୃଶ୍ୟ ନିୟମ ଭାବନ୍ତୁ; ଇଞ୍ଜିନିୟରମାନେ ସୁରକ୍ଷିତ ନିର୍ମାଣ ପାଇଁ ଏହାକୁ ବ୍ୟବହାର କରନ୍ତି।",
        "fallback": "{term} ବିଜ୍ଞାନର ପଜଲର ଏକ ଅଂଶ, ଯାହା ବାସ୍ତବ ଜଗତକୁ ବୁଝିବାରେ ସାହାଯ୍ୟ କରେ।"
    },
    "ml": {
        "bio": "{term} നെ ജീവികളുടെ പ്രധാന ഭാഗമായി കരുതുക; ഡോക്ടർമാരും ശാസ്ത്രജ്ഞരും ഇത് യഥാർത്ഥ ജീവിതത്തിൽ പഠിക്കുന്നു.",
        "chem": "{term} നെ വ്യവസായത്തിലെ പ്രധാന ഘടകമായി കരുതുക; ഇത് രാസപ്രക്രിയകൾ വേഗത്തിലാക്കുകയോ മെച്ചപ്പെടുത്തുകയോ ചെയ്യുന്നു.",
        "phys": "{term} നെ പ്രകൃതിയുടെ കാണാത്ത നിയമമായി കരുതുക; എൻജിനീയർമാർ സുരക്ഷിത നിർമ്മാണത്തിന് ഇത് ഉപയോഗിക്കുന്നു.",
        "fallback": "{term} ശാസ്ത്രത്തിന്റെ ഒരു പസിൽ ഭാഗമാണ്; ഇത് യഥാർത്ഥ ലോകം മനസ്സിലാക്കാൻ സഹായിക്കുന്നു."
    },
    "pa": {
        "bio": "{term} ਨੂੰ ਜੀਵਾਂ ਦਾ ਇੱਕ ਮਹੱਤਵਪੂਰਨ ਹਿੱਸਾ ਸਮਝੋ; ਡਾਕਟਰ ਅਤੇ ਵਿਗਿਆਨੀ ਇਸ ਨੂੰ ਹਕੀਕਤ ਵਿੱਚ ਅਧਿਐਨ ਕਰਦੇ ਹਨ।",
        "chem": "{term} ਨੂੰ ਉਦਯੋਗ ਵਿੱਚ ਇੱਕ ਮੁੱਖ ਘਟਕ ਸਮਝੋ; ਇਹ ਰਸਾਇਣਿਕ ਪ੍ਰਕਿਰਿਆਵਾਂ ਨੂੰ ਤੇਜ਼ ਜਾਂ ਬਿਹਤਰ ਬਣਾਉਂਦਾ ਹੈ।",
        "phys": "{term} ਨੂੰ ਕੁਦਰਤ ਦਾ ਅਦ੍ਰਿਸ਼੍ਯ ਨਿਯਮ ਸਮਝੋ; ਇੰਜੀਨੀਅਰ ਸੁਰੱਖਿਅਤ ਨਿਰਮਾਣ ਲਈ ਇਸ ਦਾ ਉਪਯੋਗ ਕਰਦੇ ਹਨ।",
        "fallback": "{term} ਵਿਗਿਆਨ ਦੀ ਪਜ਼ਲ ਦਾ ਇੱਕ ਟੁਕੜਾ ਹੈ ਜੋ ਅਸਲ ਦੁਨੀਆ ਨੂੰ ਸਮਝਣ ਵਿੱਚ ਮਦਦ ਕਰਦਾ ਹੈ।"
    }
}

LOCALIZATION = {
    "en": {
        "ui_title": "Concept Clarity",
        "ui_placeholder": "Enter scientific term...",
        "ui_explain_btn": "Explain",
        "ui_save_btn": "Save",
        "ui_input_required_title": "Input required",
        "ui_input_required_msg": "Please enter a scientific term.",
        "ui_recent_searches": "Recent Searches",
        "ui_clear": "Clear",
        "ui_select_language": "Select Language",
        "ui_select_difficulty": "Select Difficulty",
        "ui_simple_level": "Simple Level",
        "ui_advanced_level": "Advanced Level",
        "ui_quiz_title": "Quick Quiz",
        "ui_true": "True",
        "ui_false": "False",
        "ui_next": "Next Question →",
        "ui_finish": "Finish Quiz",
        "ui_loading_title": "Analyzing concept...",
        "ui_loading_msg": "Fetching explanation from multiple sources...",
        "ui_error_title": "Error",
        "ui_quiz_not_available": "Quiz not available.",
        "ui_quiz_completed": "Quiz Completed",
        "ui_your_score": "Your Score",
        "ui_related_concepts_label": "Related Concepts:",
        "ui_no_recent_searches": "No recent searches yet.",
        "ui_save_alert": "No explanation to save yet! Please search for a term first.",
        "ui_save_label_concept": "Concept",
        "ui_save_label_explanation": "Explanation",
        "ui_save_label_example": "Real-Life Example",
        "ui_save_generated_by": "Generated by Concept Clarity.",
        "example_template": "Think of {term} as an essential gear in a clock. In the real world, researchers study this 'gear' to understand how systems stay in sync.",
        "chem_template": "Imagine {term} is like a secret ingredient in a recipe. In industrial chemistry, using {term} correctly makes processes much faster.",
        "phys_template": "Think of {term} like the invisible rules of a sport. Engineers use {term} to build safe structures like skyscrapers or rollercoasters.",
        "eco_template": "Imagine an ecosystem like a complex house of cards where {term} is one card. If it's removed, the whole structure could wobble.",
        "wiki_template": "To visualize {term}, think of it as a tool in a scientist's toolkit providing a clear 'lens' into the natural world.",
        "fallback_template": "Think of {term} like a puzzle piece of nature. Understanding it helps us see the 'big picture' of how science connects our lives.",
        "quiz_q1": "Based on the explanation, what is a primary characteristic of {term}?",
        "quiz_q2": "Which of these terms is directly related to the study of {term}?",
        "quiz_q3": "True or False: {term} plays a significant role in its respective scientific field.",
        "quiz_explanation_q1": "{term} is defined specifically by its role in the context provided.",
        "quiz_explanation_q2": "{concept} is a key component mentioned in the context of {term}.",
        "quiz_explanation_q3": "Scientific terms represent core concepts fundamental to understanding their fields.",
        "concept_theory": "Scientific theory",
        "ui_real_life_example": "Real-Life Example",
        "ui_quick_quiz": "Quick Quiz",
        "ui_further_learning": "📚 Further Learning Resources",
        "ui_related_terms": "Related Concepts",
        "ui_translate_to_en": "Translate to English",
        "analytics_difficulty": "Academic/Expert",
        "pool_biology": ["Mitochondria", "Homeostasis", "DNA", "RNA", "Cell", "Gene", "Species"],
        "pool_physics": ["Kinetic energy", "Quantum", "Force", "Mass", "Velocity", "Gravity", "Atom"],
        "pool_chemistry": ["Catalysis", "Molecule", "Stoichiometry", "Bond", "Oxidation", "pH", "Reaction", "Element"]
    },
    "es": {
        "ui_title": "Claridad de Conceptos",
        "ui_placeholder": "Ingrese un término científico...",
        "ui_explain_btn": "Explicar",
        "ui_save_btn": "Guardar",
        "ui_input_required_title": "Se requiere entrada",
        "ui_input_required_msg": "Por favor ingrese un término científico.",
        "ui_recent_searches": "Búsquedas recientes",
        "ui_clear": "Limpiar",
        "ui_select_language": "Seleccionar idioma",
        "ui_select_difficulty": "Seleccionar dificultad",
        "ui_simple_level": "Nivel simple",
        "ui_advanced_level": "Nivel avanzado",
        "ui_real_life_example": "Ejemplo de la vida real",
        "ui_quick_quiz": "Cuestionario rápido",
        "ui_quiz_title": "Cuestionario rápido",
        "ui_further_learning": "📚 Recursos de aprendizaje adicionales",
        "ui_related_terms": "Conceptos relacionados",
        "ui_related_concepts_label": "Conceptos relacionados:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "Verdadero",
        "ui_false": "Falso",
        "ui_next": "Siguiente pregunta →",
        "ui_finish": "Finalizar cuestionario",
        "ui_loading_title": "Analizando concepto...",
        "ui_loading_msg": "Obteniendo explicación de múltiples fuentes...",
        "ui_error_title": "Error",
        "ui_quiz_not_available": "Cuestionario no disponible.",
        "ui_quiz_completed": "Cuestionario completado",
        "ui_your_score": "Tu puntuación",
        "ui_no_recent_searches": "Aún no hay búsquedas recientes.",
        "ui_save_alert": "¡No hay explicación para guardar! Primero busca un término.",
        "ui_save_label_concept": "Concepto",
        "ui_save_label_explanation": "Explicación",
        "ui_save_label_example": "Ejemplo de la vida real",
        "ui_save_generated_by": "Generado por Concept Clarity."
    },
    "fr": {
        "ui_title": "Clarté des concepts",
        "ui_placeholder": "Entrez un terme scientifique...",
        "ui_explain_btn": "Expliquer",
        "ui_save_btn": "Enregistrer",
        "ui_input_required_title": "Saisie requise",
        "ui_input_required_msg": "Veuillez entrer un terme scientifique.",
        "ui_recent_searches": "Recherches récentes",
        "ui_clear": "Effacer",
        "ui_select_language": "Sélectionner la langue",
        "ui_select_difficulty": "Sélectionner la difficulté",
        "ui_simple_level": "Niveau simple",
        "ui_advanced_level": "Niveau avancé",
        "ui_real_life_example": "Exemple de la vie réelle",
        "ui_quick_quiz": "Quiz rapide",
        "ui_quiz_title": "Quiz rapide",
        "ui_further_learning": "📚 Ressources d’apprentissage supplémentaires",
        "ui_related_terms": "Concepts liés",
        "ui_related_concepts_label": "Concepts liés :",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "Vrai",
        "ui_false": "Faux",
        "ui_next": "Question suivante →",
        "ui_finish": "Terminer le quiz",
        "ui_loading_title": "Analyse du concept...",
        "ui_loading_msg": "Récupération de l’explication depuis plusieurs sources...",
        "ui_error_title": "Erreur",
        "ui_quiz_not_available": "Quiz non disponible.",
        "ui_quiz_completed": "Quiz terminé",
        "ui_your_score": "Votre score",
        "ui_no_recent_searches": "Aucune recherche récente.",
        "ui_save_alert": "Aucune explication à enregistrer ! Recherchez d’abord un terme.",
        "ui_save_label_concept": "Concept",
        "ui_save_label_explanation": "Explication",
        "ui_save_label_example": "Exemple de la vie réelle",
        "ui_save_generated_by": "Généré par Concept Clarity."
    },
    "de": {
        "ui_title": "Konzeptklarheit",
        "ui_placeholder": "Geben Sie einen wissenschaftlichen Begriff ein...",
        "ui_explain_btn": "Erklären",
        "ui_save_btn": "Speichern",
        "ui_input_required_title": "Eingabe erforderlich",
        "ui_input_required_msg": "Bitte geben Sie einen wissenschaftlichen Begriff ein.",
        "ui_recent_searches": "Letzte Suchanfragen",
        "ui_clear": "Löschen",
        "ui_select_language": "Sprache auswählen",
        "ui_select_difficulty": "Schwierigkeitsgrad auswählen",
        "ui_simple_level": "Einfaches Niveau",
        "ui_advanced_level": "Fortgeschrittenes Niveau",
        "ui_real_life_example": "Beispiel aus dem Alltag",
        "ui_quick_quiz": "Schnelles Quiz",
        "ui_quiz_title": "Schnelles Quiz",
        "ui_further_learning": "📚 Weitere Lernressourcen",
        "ui_related_terms": "Verwandte Konzepte",
        "ui_related_concepts_label": "Verwandte Konzepte:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "Wahr",
        "ui_false": "Falsch",
        "ui_next": "Nächste Frage →",
        "ui_finish": "Quiz beenden",
        "ui_loading_title": "Konzept wird analysiert...",
        "ui_loading_msg": "Erklärung aus mehreren Quellen wird abgerufen...",
        "ui_error_title": "Fehler",
        "ui_quiz_not_available": "Quiz nicht verfügbar.",
        "ui_quiz_completed": "Quiz abgeschlossen",
        "ui_your_score": "Dein Ergebnis",
        "ui_no_recent_searches": "Noch keine letzten Suchanfragen.",
        "ui_save_alert": "Keine Erklärung zum Speichern! Bitte zuerst einen Begriff suchen.",
        "ui_save_label_concept": "Konzept",
        "ui_save_label_explanation": "Erklärung",
        "ui_save_label_example": "Beispiel aus dem Alltag",
        "ui_save_generated_by": "Erstellt von Concept Clarity."
    },
    "it": {
        "ui_title": "Chiarezza dei concetti",
        "ui_placeholder": "Inserisci un termine scientifico...",
        "ui_explain_btn": "Spiega",
        "ui_save_btn": "Salva",
        "ui_input_required_title": "Input richiesto",
        "ui_input_required_msg": "Per favore inserisci un termine scientifico.",
        "ui_recent_searches": "Ricerche recenti",
        "ui_clear": "Pulisci",
        "ui_select_language": "Seleziona lingua",
        "ui_select_difficulty": "Seleziona difficoltà",
        "ui_simple_level": "Livello semplice",
        "ui_advanced_level": "Livello avanzato",
        "ui_real_life_example": "Esempio reale",
        "ui_quick_quiz": "Quiz rapido",
        "ui_quiz_title": "Quiz rapido",
        "ui_further_learning": "📚 Risorse di approfondimento",
        "ui_related_terms": "Concetti correlati",
        "ui_related_concepts_label": "Concetti correlati:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "Vero",
        "ui_false": "Falso",
        "ui_next": "Domanda successiva →",
        "ui_finish": "Termina quiz",
        "ui_loading_title": "Analisi del concetto...",
        "ui_loading_msg": "Recupero della spiegazione da più fonti...",
        "ui_error_title": "Errore",
        "ui_quiz_not_available": "Quiz non disponibile.",
        "ui_quiz_completed": "Quiz completato",
        "ui_your_score": "Il tuo punteggio",
        "ui_no_recent_searches": "Nessuna ricerca recente.",
        "ui_save_alert": "Nessuna spiegazione da salvare! Cerca prima un termine.",
        "ui_save_label_concept": "Concetto",
        "ui_save_label_explanation": "Spiegazione",
        "ui_save_label_example": "Esempio reale",
        "ui_save_generated_by": "Generato da Concept Clarity."
    },
    "pt": {
        "ui_title": "Clareza de Conceitos",
        "ui_placeholder": "Digite um termo científico...",
        "ui_explain_btn": "Explicar",
        "ui_save_btn": "Salvar",
        "ui_input_required_title": "Entrada obrigatória",
        "ui_input_required_msg": "Por favor, insira um termo científico.",
        "ui_recent_searches": "Pesquisas recentes",
        "ui_clear": "Limpar",
        "ui_select_language": "Selecionar idioma",
        "ui_select_difficulty": "Selecionar dificuldade",
        "ui_simple_level": "Nível simples",
        "ui_advanced_level": "Nível avançado",
        "ui_real_life_example": "Exemplo da vida real",
        "ui_quick_quiz": "Quiz rápido",
        "ui_quiz_title": "Quiz rápido",
        "ui_further_learning": "📚 Recursos adicionais de aprendizagem",
        "ui_related_terms": "Conceitos relacionados",
        "ui_related_concepts_label": "Conceitos relacionados:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "Verdadeiro",
        "ui_false": "Falso",
        "ui_next": "Próxima pergunta →",
        "ui_finish": "Finalizar quiz",
        "ui_loading_title": "Analisando conceito...",
        "ui_loading_msg": "Obtendo explicação de várias fontes...",
        "ui_error_title": "Erro",
        "ui_quiz_not_available": "Quiz não disponível.",
        "ui_quiz_completed": "Quiz concluído",
        "ui_your_score": "Sua pontuação",
        "ui_no_recent_searches": "Ainda não há pesquisas recentes.",
        "ui_save_alert": "Nenhuma explicação para salvar! Pesquise um termo primeiro.",
        "ui_save_label_concept": "Conceito",
        "ui_save_label_explanation": "Explicação",
        "ui_save_label_example": "Exemplo da vida real",
        "ui_save_generated_by": "Gerado por Concept Clarity."
    },
    "ru": {
        "ui_title": "Ясность понятий",
        "ui_placeholder": "Введите научный термин...",
        "ui_explain_btn": "Объяснить",
        "ui_save_btn": "Сохранить",
        "ui_input_required_title": "Требуется ввод",
        "ui_input_required_msg": "Пожалуйста, введите научный термин.",
        "ui_recent_searches": "Недавние запросы",
        "ui_clear": "Очистить",
        "ui_select_language": "Выбрать язык",
        "ui_select_difficulty": "Выбрать уровень сложности",
        "ui_simple_level": "Простой уровень",
        "ui_advanced_level": "Продвинутый уровень",
        "ui_real_life_example": "Пример из жизни",
        "ui_quick_quiz": "Быстрый тест",
        "ui_quiz_title": "Быстрый тест",
        "ui_further_learning": "📚 Дополнительные ресурсы",
        "ui_related_terms": "Связанные понятия",
        "ui_related_concepts_label": "Связанные понятия:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "Истина",
        "ui_false": "Ложь",
        "ui_next": "Следующий вопрос →",
        "ui_finish": "Завершить тест",
        "ui_loading_title": "Анализ понятия...",
        "ui_loading_msg": "Получение объяснения из нескольких источников...",
        "ui_error_title": "Ошибка",
        "ui_quiz_not_available": "Тест недоступен.",
        "ui_quiz_completed": "Тест завершён",
        "ui_your_score": "Ваш результат",
        "ui_no_recent_searches": "Недавних запросов пока нет.",
        "ui_save_alert": "Нет объяснения для сохранения! Сначала найдите термин.",
        "ui_save_label_concept": "Понятие",
        "ui_save_label_explanation": "Объяснение",
        "ui_save_label_example": "Пример из жизни",
        "ui_save_generated_by": "Создано Concept Clarity."
    },
    "zh": {
        "ui_title": "概念澄清",
        "ui_placeholder": "请输入科学术语...",
        "ui_explain_btn": "解释",
        "ui_save_btn": "保存",
        "ui_input_required_title": "需要输入",
        "ui_input_required_msg": "请输入一个科学术语。",
        "ui_recent_searches": "最近搜索",
        "ui_clear": "清除",
        "ui_select_language": "选择语言",
        "ui_select_difficulty": "选择难度",
        "ui_simple_level": "简单级别",
        "ui_advanced_level": "高级级别",
        "ui_real_life_example": "现实生活示例",
        "ui_quick_quiz": "快速测验",
        "ui_quiz_title": "快速测验",
        "ui_further_learning": "📚 进一步学习资源",
        "ui_related_terms": "相关概念",
        "ui_related_concepts_label": "相关概念：",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "正确",
        "ui_false": "错误",
        "ui_next": "下一题 →",
        "ui_finish": "完成测验",
        "ui_loading_title": "正在分析概念...",
        "ui_loading_msg": "正在从多个来源获取解释...",
        "ui_error_title": "错误",
        "ui_quiz_not_available": "测验不可用。",
        "ui_quiz_completed": "测验已完成",
        "ui_your_score": "你的得分",
        "ui_no_recent_searches": "暂无最近搜索。",
        "ui_save_alert": "没有可保存的解释！请先搜索一个术语。",
        "ui_save_label_concept": "概念",
        "ui_save_label_explanation": "解释",
        "ui_save_label_example": "现实生活示例",
        "ui_save_generated_by": "由 Concept Clarity 生成。"
    },
    "ja": {
        "ui_title": "概念クリア",
        "ui_placeholder": "科学用語を入力してください...",
        "ui_explain_btn": "説明",
        "ui_save_btn": "保存",
        "ui_input_required_title": "入力が必要です",
        "ui_input_required_msg": "科学用語を入力してください。",
        "ui_recent_searches": "最近の検索",
        "ui_clear": "クリア",
        "ui_select_language": "言語を選択",
        "ui_select_difficulty": "難易度を選択",
        "ui_simple_level": "簡単レベル",
        "ui_advanced_level": "上級レベル",
        "ui_real_life_example": "実生活の例",
        "ui_quick_quiz": "クイズ",
        "ui_quiz_title": "クイズ",
        "ui_further_learning": "📚 追加の学習リソース",
        "ui_related_terms": "関連概念",
        "ui_related_concepts_label": "関連概念：",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "正しい",
        "ui_false": "誤り",
        "ui_next": "次の質問 →",
        "ui_finish": "クイズを終了",
        "ui_loading_title": "概念を解析中...",
        "ui_loading_msg": "複数のソースから説明を取得しています...",
        "ui_error_title": "エラー",
        "ui_quiz_not_available": "クイズは利用できません。",
        "ui_quiz_completed": "クイズ完了",
        "ui_your_score": "あなたの得点",
        "ui_no_recent_searches": "最近の検索はありません。",
        "ui_save_alert": "保存する説明がありません！まず用語を検索してください。",
        "ui_save_label_concept": "概念",
        "ui_save_label_explanation": "説明",
        "ui_save_label_example": "実生活の例",
        "ui_save_generated_by": "Concept Clarity により生成。"
    },
    "ko": {
        "ui_title": "개념 명확화",
        "ui_placeholder": "과학 용어를 입력하세요...",
        "ui_explain_btn": "설명",
        "ui_save_btn": "저장",
        "ui_input_required_title": "입력 필요",
        "ui_input_required_msg": "과학 용어를 입력하세요.",
        "ui_recent_searches": "최근 검색",
        "ui_clear": "지우기",
        "ui_select_language": "언어 선택",
        "ui_select_difficulty": "난이도 선택",
        "ui_simple_level": "쉬운 수준",
        "ui_advanced_level": "고급 수준",
        "ui_real_life_example": "실생활 예시",
        "ui_quick_quiz": "빠른 퀴즈",
        "ui_quiz_title": "빠른 퀴즈",
        "ui_further_learning": "📚 추가 학습 자료",
        "ui_related_terms": "관련 개념",
        "ui_related_concepts_label": "관련 개념:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "참",
        "ui_false": "거짓",
        "ui_next": "다음 질문 →",
        "ui_finish": "퀴즈 종료",
        "ui_loading_title": "개념 분석 중...",
        "ui_loading_msg": "여러 출처에서 설명을 가져오는 중...",
        "ui_error_title": "오류",
        "ui_quiz_not_available": "퀴즈를 사용할 수 없습니다.",
        "ui_quiz_completed": "퀴즈 완료",
        "ui_your_score": "점수",
        "ui_no_recent_searches": "최근 검색이 없습니다.",
        "ui_save_alert": "저장할 설명이 없습니다! 먼저 용어를 검색하세요.",
        "ui_save_label_concept": "개념",
        "ui_save_label_explanation": "설명",
        "ui_save_label_example": "실생활 예시",
        "ui_save_generated_by": "Concept Clarity에서 생성됨."
    },
    "hi": {
        "ui_title": "अवधारणा स्पष्टता",
        "ui_placeholder": "वैज्ञानिक शब्द दर्ज करें...",
        "ui_explain_btn": "समझाएँ",
        "ui_save_btn": "सहेजें",
        "ui_input_required_title": "इनपुट आवश्यक",
        "ui_input_required_msg": "कृपया एक वैज्ञानिक शब्द दर्ज करें।",
        "ui_recent_searches": "हाल की खोजें",
        "ui_clear": "साफ़ करें",
        "ui_select_language": "भाषा चुनें",
        "ui_select_difficulty": "कठिनाई चुनें",
        "ui_simple_level": "सरल स्तर",
        "ui_advanced_level": "उन्नत स्तर",
        "ui_real_life_example": "वास्तविक जीवन उदाहरण",
        "ui_quick_quiz": "त्वरित क्विज़",
        "ui_quiz_title": "त्वरित क्विज़",
        "ui_further_learning": "📚 अतिरिक्त सीखने के संसाधन",
        "ui_related_terms": "संबंधित अवधारणाएँ",
        "ui_related_concepts_label": "संबंधित अवधारणाएँ:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "सही",
        "ui_false": "गलत",
        "ui_next": "अगला प्रश्न →",
        "ui_finish": "क्विज़ समाप्त करें",
        "ui_loading_title": "अवधारणा का विश्लेषण हो रहा है...",
        "ui_loading_msg": "कई स्रोतों से व्याख्या प्राप्त की जा रही है...",
        "ui_error_title": "त्रुटि",
        "ui_quiz_not_available": "क्विज़ उपलब्ध नहीं है।",
        "ui_quiz_completed": "क्विज़ पूर्ण",
        "ui_your_score": "आपका स्कोर",
        "ui_no_recent_searches": "हाल की खोजें नहीं हैं।",
        "ui_save_alert": "सहेजने के लिए कोई व्याख्या नहीं! पहले कोई शब्द खोजें।",
        "ui_save_label_concept": "अवधारणा",
        "ui_save_label_explanation": "व्याख्या",
        "ui_save_label_example": "वास्तविक जीवन उदाहरण",
        "ui_save_generated_by": "Concept Clarity द्वारा जनरेटेड।"
    },
    "bn": {
        "ui_title": "ধারণা স্পষ্টতা",
        "ui_placeholder": "বৈজ্ঞানিক শব্দ লিখুন...",
        "ui_explain_btn": "ব্যাখ্যা করুন",
        "ui_save_btn": "সংরক্ষণ",
        "ui_input_required_title": "ইনপুট প্রয়োজন",
        "ui_input_required_msg": "অনুগ্রহ করে একটি বৈজ্ঞানিক শব্দ লিখুন।",
        "ui_recent_searches": "সাম্প্রতিক অনুসন্ধান",
        "ui_clear": "পরিষ্কার করুন",
        "ui_select_language": "ভাষা নির্বাচন করুন",
        "ui_select_difficulty": "কঠিনতা নির্বাচন করুন",
        "ui_simple_level": "সহজ স্তর",
        "ui_advanced_level": "উন্নত স্তর",
        "ui_real_life_example": "বাস্তব জীবনের উদাহরণ",
        "ui_quick_quiz": "দ্রুত কুইজ",
        "ui_quiz_title": "দ্রুত কুইজ",
        "ui_further_learning": "📚 অতিরিক্ত শেখার রিসোর্স",
        "ui_related_terms": "সম্পর্কিত ধারণা",
        "ui_related_concepts_label": "সম্পর্কিত ধারণা:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "সত্য",
        "ui_false": "মিথ্যা",
        "ui_next": "পরবর্তী প্রশ্ন →",
        "ui_finish": "কুইজ শেষ করুন",
        "ui_loading_title": "ধারণা বিশ্লেষণ করা হচ্ছে...",
        "ui_loading_msg": "বহু উৎস থেকে ব্যাখ্যা আনা হচ্ছে...",
        "ui_error_title": "ত্রুটি",
        "ui_quiz_not_available": "কুইজ উপলব্ধ নয়।",
        "ui_quiz_completed": "কুইজ সম্পন্ন",
        "ui_your_score": "আপনার স্কোর",
        "ui_no_recent_searches": "এখনো সাম্প্রতিক অনুসন্ধান নেই।",
        "ui_save_alert": "সংরক্ষণের জন্য ব্যাখ্যা নেই! আগে একটি শব্দ খুঁজুন।",
        "ui_save_label_concept": "ধারণা",
        "ui_save_label_explanation": "ব্যাখ্যা",
        "ui_save_label_example": "বাস্তব জীবনের উদাহরণ",
        "ui_save_generated_by": "Concept Clarity দ্বারা তৈরি।"
    },
    "te": {
        "ui_title": "భావన స్పష్టత",
        "ui_placeholder": "శాస్త్రీయ పదాన్ని నమోదు చేయండి...",
        "ui_explain_btn": "వివరించండి",
        "ui_save_btn": "సేవ్",
        "ui_input_required_title": "ఇన్‌పుట్ అవసరం",
        "ui_input_required_msg": "దయచేసి ఒక శాస్త్రీయ పదాన్ని నమోదు చేయండి.",
        "ui_recent_searches": "ఇటీవలి శోధనలు",
        "ui_clear": "తుడిచివేయి",
        "ui_select_language": "భాషను ఎంపిక చేయండి",
        "ui_select_difficulty": "కష్టతను ఎంపిక చేయండి",
        "ui_simple_level": "సరళ స్థాయి",
        "ui_advanced_level": "అధునాతన స్థాయి",
        "ui_real_life_example": "నిజ జీవిత ఉదాహరణ",
        "ui_quick_quiz": "త్వరిత క్విజ్",
        "ui_quiz_title": "త్వరిత క్విజ్",
        "ui_further_learning": "📚 అదనపు నేర్చుకునే వనరులు",
        "ui_related_terms": "సంబంధిత భావనలు",
        "ui_related_concepts_label": "సంబంధిత భావనలు:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "నిజం",
        "ui_false": "అబద్ధం",
        "ui_next": "తదుపరి ప్రశ్న →",
        "ui_finish": "క్విజ్ ముగించండి",
        "ui_loading_title": "భావనను విశ్లేషిస్తున్నాం...",
        "ui_loading_msg": "అనేక మూలాల నుండి వివరణను తెస్తున్నాం...",
        "ui_error_title": "లోపం",
        "ui_quiz_not_available": "క్విజ్ అందుబాటులో లేదు.",
        "ui_quiz_completed": "క్విజ్ పూర్తైంది",
        "ui_your_score": "మీ స్కోర్",
        "ui_no_recent_searches": "ఇటీవలి శోధనలు లేవు.",
        "ui_save_alert": "సేవ్ చేయడానికి వివరణ లేదు! ముందుగా ఒక పదాన్ని శోధించండి.",
        "ui_save_label_concept": "భావన",
        "ui_save_label_explanation": "వివరణ",
        "ui_save_label_example": "నిజ జీవిత ఉదాహరణ",
        "ui_save_generated_by": "Concept Clarity ద్వారా రూపొందించబడింది."
    },
    "mr": {
        "ui_title": "संकल्पना स्पष्टता",
        "ui_placeholder": "वैज्ञानिक संज्ञा प्रविष्ट करा...",
        "ui_explain_btn": "समजावून सांगा",
        "ui_save_btn": "जतन करा",
        "ui_input_required_title": "इनपुट आवश्यक",
        "ui_input_required_msg": "कृपया एक वैज्ञानिक संज्ञा प्रविष्ट करा.",
        "ui_recent_searches": "अलीकडील शोध",
        "ui_clear": "साफ करा",
        "ui_select_language": "भाषा निवडा",
        "ui_select_difficulty": "कठीणता निवडा",
        "ui_simple_level": "सोपे स्तर",
        "ui_advanced_level": "प्रगत स्तर",
        "ui_real_life_example": "खरे जीवन उदाहरण",
        "ui_quick_quiz": "जलद क्विझ",
        "ui_quiz_title": "जलद क्विझ",
        "ui_further_learning": "📚 अतिरिक्त शिकणारे संसाधने",
        "ui_related_terms": "संबंधित संकल्पना",
        "ui_related_concepts_label": "संबंधित संकल्पना:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "खरे",
        "ui_false": "खोटे",
        "ui_next": "पुढील प्रश्न →",
        "ui_finish": "क्विझ समाप्त",
        "ui_loading_title": "संकल्पनेचे विश्लेषण करत आहे...",
        "ui_loading_msg": "अनेक स्रोतांमधून स्पष्टीकरण घेत आहे...",
        "ui_error_title": "त्रुटी",
        "ui_quiz_not_available": "क्विझ उपलब्ध नाही.",
        "ui_quiz_completed": "क्विझ पूर्ण झाले",
        "ui_your_score": "तुमचा स्कोअर",
        "ui_no_recent_searches": "अलीकडील शोध नाहीत.",
        "ui_save_alert": "जतन करण्यासाठी स्पष्टीकरण नाही! आधी शब्द शोधा.",
        "ui_save_label_concept": "संकल्पना",
        "ui_save_label_explanation": "स्पष्टीकरण",
        "ui_save_label_example": "खरे जीवन उदाहरण",
        "ui_save_generated_by": "Concept Clarity द्वारा तयार केलेले."
    },
    "ur": {
        "ui_title": "تصور کی وضاحت",
        "ui_placeholder": "سائنسی اصطلاح درج کریں...",
        "ui_explain_btn": "وضاحت کریں",
        "ui_save_btn": "محفوظ کریں",
        "ui_input_required_title": "ان پٹ درکار",
        "ui_input_required_msg": "براہ کرم ایک سائنسی اصطلاح درج کریں۔",
        "ui_recent_searches": "حالیہ تلاشیں",
        "ui_clear": "صاف کریں",
        "ui_select_language": "زبان منتخب کریں",
        "ui_select_difficulty": "مشکلت منتخب کریں",
        "ui_simple_level": "سادہ سطح",
        "ui_advanced_level": "اعلیٰ سطح",
        "ui_real_life_example": "حقیقی زندگی کی مثال",
        "ui_quick_quiz": "فوری کوئز",
        "ui_quiz_title": "فوری کوئز",
        "ui_further_learning": "📚 مزید سیکھنے کے وسائل",
        "ui_related_terms": "متعلقہ تصورات",
        "ui_related_concepts_label": "متعلقہ تصورات:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "درست",
        "ui_false": "غلط",
        "ui_next": "اگلا سوال →",
        "ui_finish": "کوئز ختم کریں",
        "ui_loading_title": "تصور کا تجزیہ کیا جا رہا ہے...",
        "ui_loading_msg": "متعدد ذرائع سے وضاحت حاصل کی جا رہی ہے...",
        "ui_error_title": "خرابی",
        "ui_quiz_not_available": "کوئز دستیاب نہیں۔",
        "ui_quiz_completed": "کوئز مکمل",
        "ui_your_score": "آپ کا اسکور",
        "ui_no_recent_searches": "ابھی کوئی حالیہ تلاشیں نہیں۔",
        "ui_save_alert": "محفوظ کرنے کے لیے کوئی وضاحت نہیں! پہلے اصطلاح تلاش کریں۔",
        "ui_save_label_concept": "تصور",
        "ui_save_label_explanation": "وضاحت",
        "ui_save_label_example": "حقیقی زندگی کی مثال",
        "ui_save_generated_by": "Concept Clarity کے ذریعہ تیار کیا گیا۔"
    },
    "gu": {
        "ui_title": "સંકલ્પ સ્પષ્ટતા",
        "ui_placeholder": "વૈજ્ઞાનિક શબ્દ દાખલ કરો...",
        "ui_explain_btn": "સમજાવો",
        "ui_save_btn": "સાચવો",
        "ui_input_required_title": "ઇનપુટ જરૂરી",
        "ui_input_required_msg": "કૃપા કરીને વૈજ્ઞાનિક શબ્દ દાખલ કરો.",
        "ui_recent_searches": "તાજેતરની શોધો",
        "ui_clear": "સાફ કરો",
        "ui_select_language": "ભાષા પસંદ કરો",
        "ui_select_difficulty": "કઠિનાઈ પસંદ કરો",
        "ui_simple_level": "સરળ સ્તર",
        "ui_advanced_level": "એડવાંસ્ડ સ્તર",
        "ui_real_life_example": "વાસ્તવિક જીવન ઉદાહરણ",
        "ui_quick_quiz": "ઝડપી ક્વિઝ",
        "ui_quiz_title": "ઝડપી ક્વિઝ",
        "ui_further_learning": "📚 વધારાના શીખવા માટેના સ્રોતો",
        "ui_related_terms": "સંબંધિત કલ્પનાઓ",
        "ui_related_concepts_label": "સંબંધિત કલ્પનાઓ:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "સાચું",
        "ui_false": "ખોટું",
        "ui_next": "આગલો પ્રશ્ન →",
        "ui_finish": "ક્વિઝ પૂર્ણ કરો",
        "ui_loading_title": "સંકલ્પનું વિશ્લેષણ થઈ રહ્યું છે...",
        "ui_loading_msg": "ઘણા સ્ત્રોતોથી સમજાવટ મેળવી રહ્યાં છે...",
        "ui_error_title": "ભૂલ",
        "ui_quiz_not_available": "ક્વિઝ ઉપલબ્ધ નથી.",
        "ui_quiz_completed": "ક્વિઝ પૂર્ણ થયું",
        "ui_your_score": "તમારો સ્કોર",
        "ui_no_recent_searches": "હજુ તાજેતરની શોધો નથી.",
        "ui_save_alert": "સાચવવા માટે કોઈ સમજાવટ નથી! પહેલા શબ્દ શોધો.",
        "ui_save_label_concept": "સંકલ્પ",
        "ui_save_label_explanation": "સમજાવટ",
        "ui_save_label_example": "વાસ્તવિક જીવન ઉદાહરણ",
        "ui_save_generated_by": "Concept Clarity દ્વારા બનાવ્યું."
    },
    "kn": {
        "ui_title": "ಸಂಕಲ್ಪ ಸ್ಪಷ್ಟತೆ",
        "ui_placeholder": "ವೈಜ್ಞಾನಿಕ ಪದವನ್ನು ನಮೂದಿಸಿ...",
        "ui_explain_btn": "ವಿವರಿಸಿ",
        "ui_save_btn": "ಉಳಿಸಿ",
        "ui_input_required_title": "ಇನ್‌ಪುಟ್ ಅಗತ್ಯ",
        "ui_input_required_msg": "ದಯವಿಟ್ಟು ವೈಜ್ಞಾನಿಕ ಪದವನ್ನು ನಮೂದಿಸಿ.",
        "ui_recent_searches": "ಇತ್ತೀಚಿನ ಹುಡುಕಾಟಗಳು",
        "ui_clear": "ತೊಳೆ",
        "ui_select_language": "ಭಾಷೆ ಆಯ್ಕೆಮಾಡಿ",
        "ui_select_difficulty": "ಕಠಿಣತೆ ಆಯ್ಕೆಮಾಡಿ",
        "ui_simple_level": "ಸರಳ ಮಟ್ಟ",
        "ui_advanced_level": "ಉನ್ನತ ಮಟ್ಟ",
        "ui_real_life_example": "ನಿಜ ಜೀವನ ಉದಾಹರಣೆ",
        "ui_quick_quiz": "ತ್ವರಿತ ಕ್ವಿಜ್",
        "ui_quiz_title": "ತ್ವರಿತ ಕ್ವಿಜ್",
        "ui_further_learning": "📚 ಹೆಚ್ಚುವರಿ ಕಲಿಕೆ ಸಂಪನ್ಮೂಲಗಳು",
        "ui_related_terms": "ಸಂಬಂಧಿತ ಕಲ್ಪನೆಗಳು",
        "ui_related_concepts_label": "ಸಂಬಂಧಿತ ಕಲ್ಪನೆಗಳು:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "ನಿಜ",
        "ui_false": "ಸುಳ್ಳು",
        "ui_next": "ಮುಂದಿನ ಪ್ರಶ್ನೆ →",
        "ui_finish": "ಕ್ವಿಜ್ ಮುಗಿಸಿ",
        "ui_loading_title": "ಸಂಕಲ್ಪವನ್ನು ವಿಶ್ಲೇಷಿಸುತ್ತಿದೆ...",
        "ui_loading_msg": "ಅನೇಕ ಮೂಲಗಳಿಂದ ವಿವರವನ್ನು ಪಡೆಯಲಾಗುತ್ತಿದೆ...",
        "ui_error_title": "ದೋಷ",
        "ui_quiz_not_available": "ಕ್ವಿಜ್ ಲಭ್ಯವಿಲ್ಲ.",
        "ui_quiz_completed": "ಕ್ವಿಜ್ ಮುಗಿದಿದೆ",
        "ui_your_score": "ನಿಮ್ಮ ಅಂಕಗಳು",
        "ui_no_recent_searches": "ಇತ್ತೀಚಿನ ಹುಡುಕಾಟಗಳು ಇಲ್ಲ.",
        "ui_save_alert": "ಉಳಿಸಲು ವಿವರಣೆ ಇಲ್ಲ! ಮೊದಲು ಪದವನ್ನು ಹುಡುಕಿ.",
        "ui_save_label_concept": "ಸಂಕಲ್ಪ",
        "ui_save_label_explanation": "ವಿವರಣೆ",
        "ui_save_label_example": "ನಿಜ ಜೀವನ ಉದಾಹರಣೆ",
        "ui_save_generated_by": "Concept Clarity ಮೂಲಕ ಸೃಷ್ಟಿಸಲಾಗಿದೆ."
    },
    "or": {
        "ui_title": "ଧାରଣା ସ୍ପଷ୍ଟତା",
        "ui_placeholder": "ବୈଜ୍ଞାନିକ ଶବ୍ଦ ପ୍ରବେଶ କରନ୍ତୁ...",
        "ui_explain_btn": "ବ୍ୟାଖ୍ୟା କରନ୍ତୁ",
        "ui_save_btn": "ସଂରକ୍ଷଣ",
        "ui_input_required_title": "ଇନପୁଟ ଆବଶ୍ୟକ",
        "ui_input_required_msg": "ଦୟାକରି ଏକ ବୈଜ୍ଞାନିକ ଶବ୍ଦ ପ୍ରବେଶ କରନ୍ତୁ।",
        "ui_recent_searches": "ସମ୍ପ୍ରତି ଖୋଜ",
        "ui_clear": "ସାଫ କରନ୍ତୁ",
        "ui_select_language": "ଭାଷା ବାଛନ୍ତୁ",
        "ui_select_difficulty": "କଠିନତା ବାଛନ୍ତୁ",
        "ui_simple_level": "ସରଳ ସ୍ତର",
        "ui_advanced_level": "ଉନ୍ନତ ସ୍ତର",
        "ui_real_life_example": "ନିଜ ଜୀବନ ଉଦାହରଣ",
        "ui_quick_quiz": "ତ୍ୱରିତ କ୍ୱିଜ୍",
        "ui_quiz_title": "ତ୍ୱରିତ କ୍ୱିଜ୍",
        "ui_further_learning": "📚 ଅତିରିକ୍ତ ଶିକ୍ଷା ସାଧନ",
        "ui_related_terms": "ସମ୍ପର୍କିତ ଧାରଣା",
        "ui_related_concepts_label": "ସମ୍ପର୍କିତ ଧାରଣା:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "ସତ୍ୟ",
        "ui_false": "ମିଥ୍ୟା",
        "ui_next": "ପରବର୍ତ୍ତୀ ପ୍ରଶ୍ନ →",
        "ui_finish": "କ୍ୱିଜ୍ ସମାପ୍ତ",
        "ui_loading_title": "ଧାରଣା ବିଶ୍ଳେଷଣ ହେଉଛି...",
        "ui_loading_msg": "ବହୁ ସ୍ରୋତରୁ ବ୍ୟାଖ୍ୟା ଆଣାଯାଉଛି...",
        "ui_error_title": "ତ୍ରୁଟି",
        "ui_quiz_not_available": "କ୍ୱିଜ୍ ଉପଲବ୍ଧ ନୁହେଁ।",
        "ui_quiz_completed": "କ୍ୱିଜ୍ ସମାପ୍ତ",
        "ui_your_score": "ଆପଣଙ୍କ ସ୍କୋର",
        "ui_no_recent_searches": "ଏପର୍ଯ୍ୟନ୍ତ ସମ୍ପ୍ରତି ଖୋଜ ନାହିଁ।",
        "ui_save_alert": "ସଂରକ୍ଷଣ କରିବାକୁ ବ୍ୟାଖ୍ୟା ନାହିଁ! ପ୍ରଥମେ ଏକ ଶବ୍ଦ ଖୋଜନ୍ତୁ।",
        "ui_save_label_concept": "ଧାରଣା",
        "ui_save_label_explanation": "ବ୍ୟାଖ୍ୟା",
        "ui_save_label_example": "ନିଜ ଜୀବନ ଉଦାହରଣ",
        "ui_save_generated_by": "Concept Clarity ଦ୍ୱାରା ତିଆରି।"
    },
    "ml": {
        "ui_title": "ആശയം വ്യക്തമാക്കൽ",
        "ui_placeholder": "ശാസ്ത്രീയ പദം നൽകുക...",
        "ui_explain_btn": "വ്യക്തമാക്കുക",
        "ui_save_btn": "സേവ്",
        "ui_input_required_title": "ഇൻപുട്ട് ആവശ്യമാണ്",
        "ui_input_required_msg": "ദയവായി ഒരു ശാസ്ത്രീയ പദം നൽകുക.",
        "ui_recent_searches": "അടുത്തിടെ നടത്തിയ തിരച്ചിലുകൾ",
        "ui_clear": "ക്ലിയർ",
        "ui_select_language": "ഭാഷ തിരഞ്ഞെടുക്കുക",
        "ui_select_difficulty": "കഠിനത തിരഞ്ഞെടുക്കുക",
        "ui_simple_level": "സരള നില",
        "ui_advanced_level": "ഉന്നത നില",
        "ui_real_life_example": "യാഥാർത്ഥ്യ ഉദാഹരണം",
        "ui_quick_quiz": "ക്വിക് ക്വിസ്",
        "ui_quiz_title": "ക്വിക് ക്വിസ്",
        "ui_further_learning": "📚 കൂടുതൽ പഠന വിഭവങ്ങൾ",
        "ui_related_terms": "ബന്ധപ്പെട്ട ആശയങ്ങൾ",
        "ui_related_concepts_label": "ബന്ധപ്പെട്ട ആശയങ്ങൾ:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "ശരി",
        "ui_false": "തെറ്റ്",
        "ui_next": "അടുത്ത ചോദ്യം →",
        "ui_finish": "ക്വിസ് പൂർത്തിയാക്കുക",
        "ui_loading_title": "ആശയം വിശകലനം ചെയ്യുന്നു...",
        "ui_loading_msg": "പല ഉറവിടങ്ങളിൽ നിന്ന് വിശദീകരണം കൊണ്ടുവരുന്നു...",
        "ui_error_title": "പിശക്",
        "ui_quiz_not_available": "ക്വിസ് ലഭ്യമല്ല.",
        "ui_quiz_completed": "ക്വിസ് പൂർത്തിയായി",
        "ui_your_score": "നിങ്ങളുടെ സ്‌കോർ",
        "ui_no_recent_searches": "ഇപ്പോഴും അടുത്തിടെ നടത്തിയ തിരച്ചിലുകൾ ഇല്ല.",
        "ui_save_alert": "സേവ് ചെയ്യാൻ വിശദീകരണമില്ല! ആദ്യം ഒരു പദം തിരയുക.",
        "ui_save_label_concept": "ആശയം",
        "ui_save_label_explanation": "വ്യാഖ്യാനം",
        "ui_save_label_example": "യാഥാർത്ഥ്യ ഉദാഹരണം",
        "ui_save_generated_by": "Concept Clarity দ্বারা സൃഷ്ടിച്ചത്."
    },
    "pa": {
        "ui_title": "ਧਾਰਣਾ ਸਪਸ਼ਟਤਾ",
        "ui_placeholder": "ਵਿਗਿਆਨਕ ਸ਼ਬਦ ਦਰਜ ਕਰੋ...",
        "ui_explain_btn": "ਵਿਆਖਿਆ ਕਰੋ",
        "ui_save_btn": "ਸੇਵ ਕਰੋ",
        "ui_input_required_title": "ਇਨਪੁੱਟ ਦੀ ਲੋੜ",
        "ui_input_required_msg": "ਕਿਰਪਾ ਕਰਕੇ ਇੱਕ ਵਿਗਿਆਨਕ ਸ਼ਬਦ ਦਰਜ ਕਰੋ।",
        "ui_recent_searches": "ਹਾਲੀਆ ਖੋਜਾਂ",
        "ui_clear": "ਸਾਫ਼ ਕਰੋ",
        "ui_select_language": "ਭਾਸ਼ਾ ਚੁਣੋ",
        "ui_select_difficulty": "ਕਠਿਨਾਈ ਚੁਣੋ",
        "ui_simple_level": "ਸਰਲ ਪੱਧਰ",
        "ui_advanced_level": "ਉੱਚ ਪੱਧਰ",
        "ui_real_life_example": "ਅਸਲ ਜੀਵਨ ਉਦਾਹਰਨ",
        "ui_quick_quiz": "ਤੁਰੰਤ ਕਵਿਜ਼",
        "ui_quiz_title": "ਤੁਰੰਤ ਕਵਿਜ਼",
        "ui_further_learning": "📚 ਵਧੇਰੇ ਸਿੱਖਣ ਸਰੋਤ",
        "ui_related_terms": "ਸੰਬੰਧਤ ਧਾਰਣਾਵਾਂ",
        "ui_related_concepts_label": "ਸੰਬੰਧਤ ਧਾਰਣਾਵਾਂ:",
        "ui_translate_to_en": "Translate to English",
        "ui_true": "ਸੱਚ",
        "ui_false": "ਝੂਠ",
        "ui_next": "ਅਗਲਾ ਸਵਾਲ →",
        "ui_finish": "ਕਵਿਜ਼ ਖਤਮ ਕਰੋ",
        "ui_loading_title": "ਧਾਰਣਾ ਦਾ ਵਿਸ਼ਲੇਸ਼ਣ ਕੀਤਾ ਜਾ ਰਿਹਾ ਹੈ...",
        "ui_loading_msg": "ਕਈ ਸਰੋਤਾਂ ਤੋਂ ਵਿਆਖਿਆ ਲਈ ਜਾ ਰਹੀ ਹੈ...",
        "ui_error_title": "ਗਲਤੀ",
        "ui_quiz_not_available": "ਕਵਿਜ਼ ਉਪਲਬਧ ਨਹੀਂ ਹੈ।",
        "ui_quiz_completed": "ਕਵਿਜ਼ ਪੂਰਾ ਹੋਇਆ",
        "ui_your_score": "ਤੁਹਾਡਾ ਸਕੋਰ",
        "ui_no_recent_searches": "ਹਾਲੀਆ ਖੋਜਾਂ ਨਹੀਂ ਹਨ।",
        "ui_save_alert": "ਸੇਵ ਕਰਨ ਲਈ ਕੋਈ ਵਿਆਖਿਆ ਨਹੀਂ! ਪਹਿਲਾਂ ਇੱਕ ਸ਼ਬਦ ਖੋਜੋ।",
        "ui_save_label_concept": "ਧਾਰਣਾ",
        "ui_save_label_explanation": "ਵਿਆਖਿਆ",
        "ui_save_label_example": "ਅਸਲ ਜੀਵਨ ਉਦਾਹਰਨ",
        "ui_save_generated_by": "Concept Clarity ਵੱਲੋਂ ਬਣਾਇਆ ਗਿਆ।"
    },
    "ta": {
        "ui_title": "கான்செப்ட் கிளாரிட்டி",
        "ui_placeholder": "அறிவியல் சொல்லை உள்ளிடவும்...",
        "ui_explain_btn": "விளக்கம்",
        "ui_save_btn": "சேமி",
        "ui_input_required_title": "உள்ளீடு தேவை",
        "ui_input_required_msg": "தயவுசெய்து ஒரு அறிவியல் சொல்லை உள்ளிடுங்கள்.",
        "ui_recent_searches": "சமீபத்திய தேடல்கள்",
        "ui_clear": "அழி",
        "ui_select_language": "மொழியை தேர்ந்தெடுக்கவும்",
        "ui_select_difficulty": "நிலையை தேர்ந்தெடுக்கவும்",
        "ui_simple_level": "எளிய நிலை",
        "ui_advanced_level": "மேம்பட்ட நிலை",
        "ui_quiz_title": "விரைவான வினாடி வினா",
        "ui_true": "சரி",
        "ui_false": "தவறு",
        "ui_next": "அடுத்த கேள்வி →",
        "ui_finish": "வினாடி வினா முடிக்க",        "ui_loading_title": "??????? ??????????? ?????????...",
        "ui_loading_msg": "?? ??????????? ??????? ???????? ?????????????...",
        "ui_error_title": "????",
        "ui_quiz_not_available": "?????? ???? ?????????????.",
        "ui_quiz_completed": "?????? ???? ?????????",
        "ui_your_score": "?????? ?????????",
        "ui_related_concepts_label": "?????????? ????????????:",
        "ui_no_recent_searches": "?????????? ???????? ?????.",
        "ui_save_alert": "??????? ???????? ?????! ??????? ??? ?????? ???????.",
        "ui_save_label_concept": "???????",
        "ui_save_label_explanation": "????????",
        "ui_save_label_example": "??? ???????? ???????",
        "ui_save_generated_by": "Concept Clarity ????? ????????????????.",

        "example_template": "{term} என்பதை கடிகாரத்தின் ஒரு முக்கிய இயந்திரம் அல்லது சக்கரம் என்று நினைத்துப் பாருங்கள். இது உடல் எவ்வாறு சீராக இயங்குகிறது என்பதைப் புரிந்துகொள்ள உதவுகிறது.",
        "chem_template": "{term} என்பது ஒரு செய்முறையில் உள்ள ஒரு ரகசிய மூலப்பொருள் போன்றது. இது வேதியியல் செயல்முறைகளை நாட்களிலிருந்து வினாடிகளாகக் குறைக்கும்.",
        "phys_template": "{term} என்பதை ஒரு விளையாட்டின் கண்ணுக்குத் தெரியாத விதிகளைப் போல நினைத்துப் பாருங்கள். பொறியாளர்கள் பாதுகாப்பான கட்டிடங்களை உருவாக்க இதை கணக்கிடுகிறார்கள்.",
        "eco_template": "சுற்றுச்சூழல் அமைப்பை ஒரு சீட்டுக்கட்டு வீடு போல கற்பனை செய்யுங்கள், அங்கு {term} ஒரு அத்தியாவசிய அட்டையாகும்.",
        "wiki_template": "{term} என்பதை ஒரு விஞ்ஞானியின் கருவிப்பெட்டியில் உள்ள ஒரு கருவியாகக் கருதுங்கள். இது குழப்பமான அவதானிப்புகளை தெளிவான உண்மைகளாக மாற்றுகிறது.",
        "fallback_template": "{term} என்பதை இயற்கை உலகின் ஒரு புதிர் துண்டாகக் கருதுங்கள். இது நம் அன்றாட வாழ்க்கையை இயற்கையின் விதிகளுடன் இணைக்கிறது.",
        "quiz_q1": "விளக்கத்தின் அடிப்படையில், {term} என்பதன் முதன்மையான பண்பு என்ன?",
        "quiz_q2": "இந்த சொற்களில் எது {term} பற்றிய ஆய்வோடு நேரடியாக தொடர்புடையது?",
        "quiz_q3": "சரி அல்லது தவறு: {term} அதன் அந்தந்த அறிவியல் துறையில் குறிப்பிடத்தக்க பங்கைக் கொண்டுள்ளது.",
        "quiz_explanation_q1": "விவரிக்கப்பட்டுள்ள சூழலின் மூலம் {term} சிறப்பாக வரையறுக்கப்படுகிறது.",
        "quiz_explanation_q2": "{concept} என்பது {term} தொடர்பான சூழலில் உள்ள ஒரு முக்கிய அங்கமாகும்.",
        "quiz_explanation_q3": "அறிவியல் சொற்கள் அவற்றின் துறைகளைப் புரிந்துகொள்வதற்கு அவசியமானவை.",
        "concept_theory": "அறிவியல் கோட்பாடு",
        "ui_real_life_example": "நிஜ வாழ்க்கை உதாரணம்",
        "ui_quick_quiz": "விரைவான வினாடி வினா",
        "ui_further_learning": "📚 கூடுதல் கற்றல் ஆதாரங்கள்",
        "ui_related_terms": "தொடர்புடைய கருத்துக்கள்",
        "ui_translate_to_en": "இந்த விளக்கத்தை ஆங்கிலத்தில் பார்க்க",
        "analytics_difficulty": "கல்விசார்/நிபுணர்",
        "pool_biology": ["மைட்டோகாண்ட்ரியா", "DNA", "RNA", "உயிர்மம்", "மரபணு", "சிற்றினம்", "உயிரினம்", "தாவரம்"],
        "pool_physics": ["இயக்க ஆற்றல்", "குவாண்டம்", "விசை", "நிறை", "திசைவேகம்", "ஈர்ப்பு", "அணு", "விதி"],
        "pool_chemistry": ["வினைவேக மாற்றம்", "மூலக்கூறு", "வேதிப்பிணைப்பு", "ஆக்ஸிஜனேற்றம்", "pH அளவு", "வேதிவினைகள்", "தனிமம்", "கரைசல்"]
    }
}

def _get_loc(language='en'):
    base = dict(LOCALIZATION.get("en", {}))
    if language and language in LOCALIZATION:
        base.update(LOCALIZATION[language])
    return base

STOPWORDS = {
    "about", "after", "again", "also", "among", "and", "another", "are", "because",
    "been", "being", "between", "both", "can", "cells", "concept", "each", "from",
    "have", "into", "its", "more", "most", "other", "over", "such", "that", "their",
    "them", "these", "this", "those", "through", "used", "using", "very", "when",
    "which", "with", "within", "without",
    "மற்றும்", "என்பது", "ஒரு", "இந்த", "இருந்து", "ஆகும்", "உள்ளது"
}

def _clean_text(text, language='en'):
    if not text: return ""
    # 1. Strip Wikipedia headers
    text = re.sub(r"==.*?==\s*", " ", text)
    # 2. Strip citations
    text = re.sub(r"\[\d+\]", "", text)
    
    if language != 'en' and language not in LATIN_SCRIPT_LANGS:
        # 3. Strip parenthetical content containing any Latin letters
        text = re.sub(r"\s*\([^)]*[A-Za-z][^)]*\)", "", text)
        # 4. Strip any word-like sequence that contains Latin letters
        # We catch standalone scientific names and titles
        text = re.sub(r"[A-Za-z0-9][A-Za-z0-9.\-']*[A-Za-z0-9.\-']*", "", text)
        # 5. Clean up residue like "=" or stray numbers or punctuation combos
        text = re.sub(r"\s+=\s+", " ", text)
        text = re.sub(r"\s*[=]\s*", " ", text)
        text = re.sub(r"\s+\.\s+", ". ", text)
        text = re.sub(r"\s*\(\s*\)", "", text) # Empty brackets
        
    return re.sub(r"\s+", " ", text).strip()

def _first_sentences(text, max_sentences=12, language='en'):
    cleaned = _clean_text(text, language)
    parts_raw = re.split(r"(?<=[.!?])\s+", cleaned)
    parts = []
    if language == 'ta':
        for p in parts_raw:
            # Only keep sentences that have Tamil content
            if any('\u0b80' <= c <= '\u0bff' for c in p):
                parts.append(p)
    else:
        parts = list(parts_raw)
    
    res_list = []
    for i in range(min(len(parts), max_sentences)):
        res_list.append(str(parts[i]))
    return " ".join(res_list).strip()

def _is_valid_related_term(candidate, term):
    if not candidate or len(candidate) > 32 or ":" in candidate: return False
    term_low = (term or "").lower()
    cand_low = candidate.lower()
    if cand_low == term_low: return False
    banned = {"help", "template", "wikipedia", "article", "page", "category"}
    return cand_low not in banned

def _http_get_json(url):
    req = request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
        return json.loads(resp.read().decode("utf-8"))

def _extract_related_terms(term, text, language='en'):
    words = re.findall(r"\b\w{4,}\b", text or "")
    candidates = []
    seen = { (term or "").lower() }
    for w in words:
        low = w.lower()
        if low in STOPWORDS or low in seen: continue
        # Strict Latin filter for non-English
        if language != 'en' and language not in LATIN_SCRIPT_LANGS and re.match(r"^[A-Za-z\s\-]+$", w) and len(w) > 3: continue
        seen.add(low)
        candidates.append(w.capitalize())
        if len(candidates) >= 4: break
    if len(candidates) < 2:
        loc = _get_loc(language)
        return [str(loc.get("concept_theory", "Science")), "Research"]
    return candidates

def _refine_related_terms(term, candidate_terms, explanation, language='en'):
    cleaned = []
    seen = { (term or "").lower() }
    for item in (candidate_terms or []):
        cand = str(item).strip()
        if not _is_valid_related_term(cand, term): continue
        if language != 'en' and language not in LATIN_SCRIPT_LANGS and re.match(r"^[A-Za-z\s\-]+$", cand) and len(cand) > 3: continue
        if cand.lower() in seen: continue
        seen.add(cand.lower())
        cleaned.append(cand)
        if len(cleaned) >= 4: break
    
    if len(cleaned) < 4:
        fallbacks = _extract_related_terms(term, explanation, language)
        for f in fallbacks:
            if f.lower() not in seen:
                cleaned.append(f)
                seen.add(f.lower())
                if len(cleaned) >= 4: break
    return cleaned[:4]

def _real_life_example(term, explanation, source, language='en'):
    loc = dict(_get_loc(language))
    if language in REAL_LIFE_TEMPLATES:
        tmpl = REAL_LIFE_TEMPLATES[language]
        text = (explanation or "").lower()
        if any(k in text for k in BIOLOGY_KEYWORDS):
            return str(tmpl.get("bio", "")).format(term=term)
        if any(k in text for k in CHEMISTRY_KEYWORDS):
            return str(tmpl.get("chem", "")).format(term=term)
        if any(k in text for k in PHYSICS_KEYWORDS):
            return str(tmpl.get("phys", "")).format(term=term)
        return str(tmpl.get("fallback", "")).format(term=term)
    text = (explanation or "").lower()
    if any(k in text for k in BIOLOGY_KEYWORDS):
        return str(loc.get("example_template", "")).format(term=term)
    if any(k in text for k in CHEMISTRY_KEYWORDS):
        return str(loc.get("chem_template", "")).format(term=term)
    if any(k in text for k in PHYSICS_KEYWORDS):
        return str(loc.get("phys_template", "")).format(term=term)
    return str(loc.get("fallback_template", "")).format(term=term)

def _wikipedia_explanation(term, language='en', difficulty='advanced'):
    try:
        q = parse.quote(term)
        search = _http_get_json(f"https://{language}.wikipedia.org/w/api.php?action=query&list=search&srsearch={q}&format=json")
        hits = search.get("query", {}).get("search", [])
        title = term
        if isinstance(hits, list) and len(hits) > 0:
            first_hit = hits[0]
            if isinstance(first_hit, dict):
                title = str(first_hit.get("title", term))
        
        content_url = f"https://{language}.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&format=json&titles={parse.quote(title)}"
        content = _http_get_json(content_url)
        pages = content.get("query", {}).get("pages", {})
        page = {}
        if isinstance(pages, dict) and len(pages) > 0:
            page = next(iter(pages.values()), {})
        
        extract = _first_sentences(str(page.get("extract", "")), 18 if difficulty=='advanced' else 6, language)
        if not extract: return None
        
        # Get intro links for better related terms
        intro_url = f"https://{language}.wikipedia.org/w/api.php?action=parse&prop=text&section=0&format=json&page={parse.quote(title)}"
        intro_data = _http_get_json(intro_url)
        html = intro_data.get("parse", {}).get("text", {}).get("*", "")
        links = re.findall(r'<a [^>]*title="([^"]+)"[^>]*>', html)
        
        return {
            "term": title, "explanation": extract, "source": "wikipedia",
            "related_terms": _refine_related_terms(title, links, extract, language),
            "real_life_example": _real_life_example(title, extract, "wikipedia", language)
        }
    except: return None

def _generate_quiz(term, explanation, language='en'):
    loc = dict(_get_loc(language))
    words = re.findall(r"\b\w{5,}\b", explanation or "")
    concepts = [w for w in words if w.lower() not in STOPWORDS and w.lower() != (term or "").lower()]
    # Strict filter for quiz answers/distractors
    if language != 'en' and language not in LATIN_SCRIPT_LANGS:
        concepts = [c for c in concepts if not re.match(r"^[A-Za-z]+$", c)]
    
    # Detect theme for Distractor Pool
    exp_lower = (explanation or "").lower()
    if any(k in exp_lower for k in BIOLOGY_KEYWORDS):
        pool_key = "pool_biology"
    elif any(k in exp_lower for k in PHYSICS_KEYWORDS):
        pool_key = "pool_physics"
    else:
        pool_key = "pool_chemistry"
    
    pool_raw = loc.get(pool_key, [])
    pool = []
    if isinstance(pool_raw, list):
        pool = [str(x) for x in pool_raw]
        
    final = []
    seen_final = set()
    for c in (concepts + pool):
        c_str = str(c)
        if c_str.lower() not in seen_final:
            final.append(c_str)
            seen_final.add(c_str.lower())
    
    # Safe slicing for answers
    ans_list = []
    dist_pool = []
    for idx_f, val_f in enumerate(final):
        if idx_f < 3:
            ans_list.append(val_f)
        else:
            dist_pool.append(val_f)
    if len(dist_pool) < 3: dist_pool += ["Process", "Evidence", "System"]
    
    questions = []
    for i in range(min(3, len(ans_list))):
        if i == 2:
            true_label = str(loc.get("ui_true", "True"))
            false_label = str(loc.get("ui_false", "False"))
            questions.append({
                "question": str(loc.get("quiz_q3", "True or False: {term} plays a significant role in its respective scientific field.")).format(term=term),
                "options": [true_label, false_label],
                "answer": true_label,
                "explanation": str(loc.get("quiz_explanation_q3", "Scientific terms represent core concepts fundamental to understanding their fields.")).format(term=term),
                "related_concepts": []
            })
            continue

        ans = str(ans_list[i])
        dists = random.sample(dist_pool, 3)
        opts = [ans] + dists
        random.shuffle(opts)
        questions.append({
            "question": str(loc.get(f"quiz_q{i+1}", "Question about {term}")).format(term=term),
            "options": opts, "answer": ans,
            "explanation": str(loc.get(f"quiz_explanation_q{i+1}", "Correct because of {concept}")).format(term=term, concept=ans),
            "related_concepts": dists[:2]
        })
    return { "questions": questions, "advanced_analytics": { "difficulty": str(loc.get("analytics_difficulty", "Advanced")) } }

def _fallback_explanation(term, language='en'):
    readable = (term or "").strip() or "Concept"
    if language == 'ta':
        explanation = (
            f"{readable} என்பது ஒரு அடிப்படை அறிவியல் கருத்து ஆகும். "
            f"இது இயற்கை நிகழ்வுகள் எவ்வாறு நிகழ்கின்றன என்பதை விளக்கும் ஒரு தர்க்கரீதியான கட்டமைப்பை வழங்குகிறது."
        )
        related = ["அறிவியல்", "ஆராய்ச்சி"]
    else:
        explanation = (
            f"{readable} is a fundamental scientific concept that provides a logical framework for understanding natural phenomena. "
            f"It helps connect observations to explanations in a consistent, testable way. "
            f"Scientists use it to build models, make predictions, and explain results."
        )
        related = ["Science", "Research"]
    return {
        "term": readable, "explanation": explanation, "related_terms": related,
        "real_life_example": _real_life_example(readable, explanation, "fallback", language),
        "source": "fallback"
    }

def _apply_difficulty(explanation, difficulty, language='en'):
    if not explanation:
        return explanation
    if difficulty == 'advanced':
        return explanation
    # Simple mode: shorten to a few sentences for readability.
    simple_sentences = 1 if language == 'en' else 1
    shortened = _first_sentences(explanation, simple_sentences, language)
    return shortened or explanation

def generate_explanation(term, language='en', difficulty='advanced'):
    res = _wikipedia_explanation(term, language, difficulty)
    if not res:
        res = _fallback_explanation(term, language)
    res["explanation"] = _apply_difficulty(res.get("explanation", ""), difficulty, language)
    res["quiz"] = _generate_quiz(res.get("term", term), res.get("explanation", ""), language)
    res["ui"] = dict(_get_loc(language))
    return res
