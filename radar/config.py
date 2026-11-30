"""Topic definitions, arXiv queries and school patterns for paper-radar."""
import re

USER_AGENT = "paper-radar/1.0 (research tracker; contact: paper-radar@users.noreply.github.com)"
OPENALEX_MAILTO = "paper-radar@users.noreply.github.com"

FIRST_RUN_DAYS = 7          # lookback on the very first run
OVERLAP_DAYS = 4            # re-query this many days before the last run (arXiv announce lag)
RECHECK_DAYS = 14           # keep re-checking unresolved affiliations for this long

SITE_URL = ""               # filled from data/site.json if present

# ---------------------------------------------------------------- arXiv queries
# Each query is an arXiv API search_query fragment (submittedDate range appended at runtime).
# Recall comes from the queries, precision from the local classifier below.
CATS = ["cs.RO", "cs.AI", "cs.CV", "cs.CL", "cs.HC", "cs.LG", "cs.MA", "cs.SD", "eess.SY", "eess.AS", "eess.IV", "cs.MM"]
_cat = "(" + " OR ".join(f"cat:{c}" for c in CATS) + ")"

def _any(fields, phrases):
    parts = []
    for p in phrases:
        q = f'"{p}"' if " " in p or "-" in p else p
        for f in fields:
            parts.append(f"{f}:{q}")
    return "(" + " OR ".join(parts) + ")"

COCKPIT_PHRASES = [
    "in-cabin", "in cabin", "cockpit", "in-vehicle", "in-car", "driver monitoring", "driver distraction",
    "driver drowsiness", "driver fatigue", "driver state", "occupant", "automotive assistant",
    "vehicle assistant", "car assistant", "automotive voice", "automotive HMI", "takeover request",
    "automotive user interface", "in-vehicle assistant", "driver emotion", "passenger",
    # broadened 2026-11-24
    "infotainment", "head-up display", "AR-HUD", "driver attention", "driver alertness", "distracted driving", "drowsy driving",
    "automotive UX", "car interior", "vehicle interior", "in-vehicle agent", "voice assistant vehicle", "non-driving related",
    "driver gaze", "driver workload", "driver trust", "automated vehicle takeover", "cockpit agent", "automotive large model",
]
EMBODIED_PHRASES = [
    "embodied", "vision-language-action", "humanoid", "dexterous", "robot manipulation",
    "robotic manipulation", "sim-to-real", "sim2real", "visuomotor", "diffusion policy",
    "robot learning", "robot policy", "bimanual", "mobile manipulation", "legged robot",
    "quadruped", "vision-language navigation", "world model", "imitation learning", "grasping",
]

QUERIES = {
    # all of cs.RO is fetched and classified locally (≈60–90/day), plus keyword queries elsewhere
    "ro_all": "cat:cs.RO",
    "embodied_kw": _cat + " AND " + _any(["ti", "abs"], EMBODIED_PHRASES),
    "cockpit_hci": "(cat:cs.HC OR cat:cs.CL OR cat:cs.SD OR cat:eess.AS OR cat:cs.MM) AND " + _any(["ti", "abs"], ["vehicle", "driver", "driving", "car", "automotive", "cockpit", "cabin"]),
    "cockpit_kw": _any(["ti", "abs"], COCKPIT_PHRASES),
    "cockpit_title": "(cat:cs.HC OR cat:cs.CV OR cat:cs.CL OR cat:cs.RO OR cat:eess.SP OR cat:eess.AS OR cat:cs.SD OR cat:cs.AI OR cat:cs.LG OR cat:cs.MM OR cat:eess.IV) AND "
                     + _any(["ti"], ["driver", "drivers", "vehicle", "car", "automotive", "cabin", "cockpit", "passenger", "occupant"]),
    "edge_kw": "(cat:cs.LG OR cat:cs.CL OR cat:cs.AI OR cat:cs.CV OR cat:cs.RO OR cat:cs.AR OR cat:cs.DC OR cat:cs.MA OR cat:cs.HC) AND "
               + _any(["ti", "abs"], ["on-device", "edge deployment", "edge devices", "Jetson", "NPU", "agent memory", "long-term memory", "cross-device"]),
    # vertical / domain-specific model training: training cue AND domain cue AND model cue (precision from classify)
    "vertical_kw": "(cat:cs.CL OR cat:cs.LG OR cat:cs.AI OR cat:cs.CV OR cat:cs.IR OR cat:cond-mat.mtrl-sci OR cat:physics.chem-ph OR cat:q-bio.QM) AND "
                   + _any(["ti", "abs"], ["fine-tuning", "fine-tuned", "continued pre-training", "continual pre-training", "continued pretraining", "domain-adaptive",
                                         "instruction tuning", "LoRA", "post-training", "distillation", "SFT", "parameter-efficient"]) + " AND "
                   + _any(["ti", "abs"], ["domain-specific", "medical", "clinical", "biomedical", "financial", "legal", "materials", "chemistry", "scientific",
                                         "industrial", "automotive", "vertical", "manufacturing"]) + " AND "
                   + _any(["ti", "abs"], ["LLM", "LLMs", "language model", "language models", "foundation model", "foundation models", "VLM", "VLMs", "MLLM"]),
}

# ---------------------------------------------------------------- local classifier
def _rx(words):
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(words) + r")(?![a-z0-9])", re.I)

COCKPIT_STRONG = _rx([
    r"in-?cabin", r"smart cockpits?", r"intelligent cockpits?", r"vehicle cockpits?", r"automotive cockpits?",
    r"digital cockpits?", r"car cockpits?", r"cockpit (?:agent|assistant|interaction)s?",
    r"in-?car (?:assistant|agent|voice|interaction|interface|conversational|dialog(?:ue)?|infotainment|ai|llm)s?",
    r"in-?vehicle (?:assistant|agent|voice|interaction|interface|conversational|dialog(?:ue)?|infotainment|ai|llm|intelligent agent|user|hmi|speech)s?",
    r"(?:vehicle|car|automotive|driving) (?:voice |virtual |intelligent |conversational |ai |llm |personal )?assistants?",
    r"driver monitoring", r"driver (?:distraction|drowsiness|fatigue|emotion|attention|state|intention|activity|behaviou?r recognition)",
    r"distracted driv(?:ing|ers?)", r"drowsy driv(?:ing|ers?)", r"occupant (?:monitoring|detection|behaviou?r|state|safety)",
    r"automotive (?:hmi|user interfaces?|ux|human-machine|voice|speech|llm|large language|multimodal)",
    r"human-vehicle interaction", r"driver-vehicle interaction", r"take-?over requests?", r"impaired driving", r"driver impairment",
    r"automotive (?:agent|assistant)s?", r"vehicle (?:hmi|human-machine interface)", r"cabin monitoring",
    r"in-?vehicle (?:hmi|human-machine)", r"passenger (?:experience|interaction|comfort|monitoring)",
    # broadened 2026-11-24 (cockpit recall): HMI / HUD / infotainment / occupant state / in-car agents
    r"in-?(?:vehicle|car) (?:anthropomorphic |conversational |voice |intelligent |ai |llm[- ]based |proactive )?(?:agents?|assistants?|robots?)",
    r"infotainment(?: systems?)?", r"ar-?huds?", r"(?:automotive|vehicle|in-?vehicle|in-?car|windshield|car) (?:ar |augmented reality )?(?:head-?up displays?|huds?)",
    r"windshield displays?", r"driver-?facing (?:cameras?|video|monitoring)", r"cabin cameras?",
    r"(?:vehicle|car) occupants?", r"child presence detection", r"seat ?belt (?:detection|usage|use)",
    r"driver (?:alertness|warning (?:systems?|interfaces?|hmi)|coaching|feedback|mental (?:states?|workload|health)|workload|stress|cognitive load|engagement|"
    r"readiness|trust|gaze|head pose|hand(?:s|-on)?|phone use|secondary tasks?|vigilance|sleepiness|well-?being|health|physiolog\w*|takeovers?)",
    r"passengers? (?:cognition|hazard perception|neural responses?|states?|emotions?|trust|well-?being|motion sickness|preferences?)",
    r"(?:vehicle|driving|car) motion sickness", r"(?:automated|autonomous|conditionally automated) (?:vehicle|driving) takeovers?",
    r"takeover (?:performance|time|requests?|readiness|quality|behaviou?r)s?",
    r"(?:in-?vehicle|in-?car|driver|occupant) (?:r?ppg|remote-?ppg|heart rate|vital signs?|respiration|physiological signals?)",
    r"(?:vehicle|car|in-?car|in-?vehicle) voice (?:commands?|control|interaction|interfaces?)",
    r"(?:automotive|in-?vehicle|in-?car|cockpit) (?:large language|large|foundation|multimodal large language|vision-language) models?",
    r"cockpit (?:socs?|chips?|domain controllers?|computing platforms?)", r"automotive (?:guis?|ui testing|gui testing)",
    r"non-driving[- ]related (?:activities|tasks)", r"(?:smartphones?|mobile (?:phones?|devices?)),? (?:\w+ )?(?:and|or) in-?vehicle (?:systems?|devices?|scenarios?|screens?)",
    r"(?:automated|autonomous) vehicle (?:hmi|interfaces?|users?|passengers?|occupants?)",
])
COCKPIT_VEHICLE = _rx([r"vehicles?", r"cars?", r"automotive", r"drivers?", r"driving", r"passengers?", r"cockpits?", r"cabin", r"in-?vehicle", r"in-?car"])
COCKPIT_AI = _rx([r"assistants?", r"agents?", r"llms?", r"large language models?", r"multimodal", r"multi-modal", r"voice", r"speech",
                  r"dialog(?:ue)?s?", r"conversational", r"gestures?", r"gaze", r"emotions?", r"hmi", r"human-machine", r"user interfaces?",
                  r"interaction", r"vision-language", r"vlms?", r"mllms?"])
COCKPIT_EXCLUDE = _rx([r"in-?vehicle networks?", r"can bus", r"controller area network", r"intrusion detection", r"v2x",
                       r"vehicular networks?", r"aircraft", r"aviation", r"flight deck", r"pilots?", r"helicopter",
                       r"electric vehicle charging", r"battery", r"vehicle routing", r"traffic signal", r"spacecraft",
                       r"building (?:energy|occupants?|automation)", r"smart buildings?", r"space heating", r"indoor (?:comfort|environments?)",
                       r"air traffic control", r"train drivers?", r"motor drivers?", r"gate drivers?", r"device drivers?",
                       r"vanets?", r"vehicular ad hoc networks?", r"insurance"])
# Driving-stack papers (perception/planning) are NOT cockpit unless a strong cockpit phrase appears.
# sentence-level co-occurrence: occupant-centric term + human-state / interaction term
COCKPIT_OCC = _rx([r"drivers?", r"passengers?", r"occupants?", r"in-?cabin", r"cabin", r"in-?car", r"in-?vehicle", r"cockpits?", r"vehicle users?", r"car users?"])
COCKPIT_HUMAN = _rx([r"gaze", r"eye[- ]tracking", r"emotions?", r"affective", r"distract\w*", r"drows\w*", r"fatigue", r"impair\w*", r"physiological",
                     r"heart rate", r"respirat\w*", r"vital signs?", r"voice", r"speech", r"spoken", r"dialog(?:ue)?s?", r"conversation\w*",
                     r"assistants?", r"gestures?", r"comfort", r"motion sickness", r"trust", r"hmi", r"human-machine", r"interfaces?",
                     r"wheelchairs?", r"accessib\w*", r"infotainment", r"personali[sz]\w*", r"workload", r"situation(?:al)? awareness",
                     r"take-?over", r"cognitive load", r"stress", r"intentions?", r"user experience", r"llm[- ]based agents?", r"in-?cabin",
                     r"eeg", r"brain-computer", r"hazard perception", r"mental states?", r"r?ppg", r"anthropomorphic", r"head-?up displays?",
                     r"user stud(?:y|ies)", r"participants"])
DRIVING_STACK = _rx([r"autonomous driving", r"self-driving", r"trajectory prediction", r"motion planning", r"lidar", r"bev",
                     r"3d object detection", r"end-to-end driving", r"driving policy", r"occupancy",
                     r"signali[sz]ed intersections?", r"traffic simulation", r"car-following", r"lane-?changing", r"personal mobility",
                     r"crowd navigation", r"accident anticipation", r"traffic-sign", r"lane-?departure", r"mixed traffic",
                     r"driving behaviou?r modell?ing", r"red-light", r"traffic lights?"])

EMB_STRONG = _rx([
    r"embodied", r"vision-language-action", r"vlas?", r"humanoids?", r"dexterous", r"(?:robot|robotic) manipulation",
    r"manipulation (?:policy|policies|tasks?|skills?)", r"sim-?to-?real", r"sim2real", r"real-?to-?sim", r"visuomotor",
    r"diffusion polic(?:y|ies)", r"robot learning", r"robot (?:policy|policies)", r"bimanual", r"mobile manipulation",
    r"legged (?:robots?|locomotion)", r"quadrupeds?", r"vision-language navigation", r"vln", r"object-?goal navigation",
    r"grasp(?:ing)?", r"teleoperation", r"robot foundation models?", r"generalist (?:robot )?polic(?:y|ies)",
    r"loco-?manipulation", r"whole-body control", r"in-hand manipulation", r"robotic assembly", r"cross-embodiment",
    r"action (?:chunking|tokeni[sz]ation|experts?)", r"contact-rich", r"locomotion polic(?:y|ies)", r"robot control", r"human-to-robot", r"robot-learning", r"world action models?", r"robot (?:world models?|data)",
    r"pick-and-place", r"articulated objects?", r"deformable object manipulation", r"tactile",
    r"wams?", r"latent actions?", r"robot arms?", r"robotic arms?", r"embodiments?", r"physical ai",
])
EMB_ROBOT = _rx([r"robots?", r"robotic", r"embodied (?:ai|agents?|intelligence|tasks?|navigation|reasoning|planning|models?)", r"manipulat\w*", r"humanoids?", r"quadrupeds?", r"grippers?", r"end-effectors?"])
EMB_WM = _rx([r"world models?", r"world modell?ing", r"world-model"])
EMB_EXCLUDE = _rx([r"deepfakes?", r"stock", r"prices?", r"financ\w*", r"econom\w*", r"language world models?", r"formal verification", r"medical imag\w*", r"protein", r"molecul\w*", r"ultrasound", r"rats?", r"mice", r"neural circuits?"])
EMB_ACT = _rx([r"actions?", r"action-conditioned", r"planning", r"planners?", r"control", r"polic(?:y|ies)", r"agents?", r"driving", r"navigation"])
EMB_RO_LEARN = _rx([r"polic(?:y|ies)", r"learning-based", r"learned", r"diffusion", r"flow matching", r"pre-?train\w*", r"foundation models?",
                    r"transformers?", r"language", r"vlms?", r"llms?", r"reinforcement learning", r"imitation", r"demonstrations?", r"world models?", r"data-driven"])
EMB_CLASSIC = _rx([r"odometry", r"slam", r"lidar", r"path planning", r"trajectory optimization", r"state estimation", r"localization",
                   r"swarms?", r"uavs?", r"auvs?", r"asvs?", r"marine", r"underwater", r"formation", r"autonomous racing"])
EMB_LEARN = _rx([r"world models?", r"imitation learning", r"reinforcement learning", r"policy learning", r"foundation models?",
                 r"vision-language models?", r"vlms?", r"llms?", r"large language models?", r"demonstrations?", r"behavio(?:u)?r cloning"])
EMB_DRIVING_OK = _rx([r"vision-language-action", r"vlas?", r"world models?"])
DRIVING = _rx([r"autonomous driving", r"self-driving", r"end-to-end driving", r"driving"])

# Chinese keyword tags ------------------------------------------------------
TAGS = [
    # (regex, tag, topic or None)
    (r"vision-language-action|(?<![a-z])vlas?(?![a-z])", "VLA 模型", None),
    (r"world (?:action )?models?", "世界模型", None),
    (r"humanoids?", "人形机器人", "embodied"),
    (r"dexterous|in-hand manipulation|multi-fingered", "灵巧手", "embodied"),
    (r"bimanual|dual-arm", "双臂操作", "embodied"),
    (r"mobile manipulation|loco-?manipulation", "移动操作", "embodied"),
    (r"grasp", "抓取", "embodied"),
    (r"manipulat", "机器人操作", "embodied"),
    (r"sim-?to-?real|sim2real|real-?to-?sim", "仿真到真实", "embodied"),
    (r"imitation learning|behaviou?r cloning|demonstrations?", "模仿学习", "embodied"),
    (r"reinforcement learning|(?<![a-z])rl(?![a-z])", "强化学习", None),
    (r"diffusion polic|flow matching", "扩散/流匹配策略", "embodied"),
    (r"legged|quadruped|locomotion", "足式运动", "embodied"),
    (r"navigation|(?<![a-z])vln(?![a-z])", "导航", "embodied"),
    (r"tactile|touch sensing", "触觉", "embodied"),
    (r"teleoperation", "遥操作/数据采集", "embodied"),
    (r"benchmark", "基准评测", None),
    (r"dataset", "数据集", None),
    (r"large language models?|(?<![a-z])llms?(?![a-z])", "大语言模型", None),
    (r"vision-language models?|(?<![a-z])vlms?(?![a-z])|multimodal large language|(?<![a-z])mllms?(?![a-z])", "多模态大模型", None),
    (r"(?<![a-z])agents?(?![a-z])|agentic", "智能体", None),
    (r"driver monitoring|driver (?:distraction|drowsiness|fatigue|state|attention)|distracted driv|drowsy", "驾驶员状态监测", "cockpit"),
    (r"in-?cabin|occupant|cabin monitoring", "舱内感知", "cockpit"),
    (r"voice|speech|spoken|dialog|conversational", "语音/对话交互", "cockpit"),
    (r"gesture|gaze|eye[- ]tracking", "手势/视线交互", "cockpit"),
    (r"emotion|affective", "情感识别", "cockpit"),
    (r"take-?over", "接管请求", "cockpit"),
    (r"head-?up display|(?<![a-z])(?:ar-?)?huds?(?![a-z])|windshield display", "抬头显示/AR-HUD", "cockpit"),
    (r"infotainment", "车载信息娱乐", "cockpit"),
    (r"(?<![a-z])eeg(?![a-z])|physiolog|heart rate|(?<![a-z])r?ppg(?![a-z])|vital sign|respirat", "生理信号", "cockpit"),
    (r"(?<![a-z])hmi(?![a-z])|human-machine interface|user interface|(?<![a-z])ux(?![a-z])|user experience", "人机界面/体验", "cockpit"),
    (r"on-?device|edge (?:ai|inference|deployment|devices?)|embedded|jetson|orin|(?<![a-z])npus?(?![a-z])|smartphones?|mobile (?:phones?|devices?)", "端侧部署", "edge"),
    (r"quantiz|low-?bit|pruning|model compression|distill|small (?:language )?models?|(?<![a-z])slms?(?![a-z])", "模型压缩", "edge"),
    (r"kv[- ]cache|speculative decoding|efficient inference|inference (?:acceleration|latency|speed)|latency", "推理加速", "edge"),
    (r"long-?term memory|agent memory|episodic memory|memory (?:mechanism|module|system|bank|management)|personali[sz]", "智能体记忆", "edge"),
    (r"cross-?device|multi-?device|device-?cloud|edge-?cloud|cloud-?edge", "跨设备协同", "edge"),
    (r"continu(?:ed|al) pre-?train|domain-?adaptive pre-?train|further pre-?train", "继续预训练", "vertical"),
    (r"fine-?tun|(?<![a-z])sft(?![a-z])|instruction[- ]tun", "领域微调/SFT", "vertical"),
    (r"(?<![a-z])q?lora(?![a-z])|(?<![a-z])peft(?![a-z])|parameter-efficient|low-rank adaptation", "LoRA/PEFT", "vertical"),
    (r"rlhf|(?<![a-z])(?:dpo|grpo|rlvr)(?![a-z])|preference optimi|reinforcement fine-?tun", "偏好对齐/RL 后训练", "vertical"),
    (r"distill", "蒸馏", "vertical"),
    (r"medical|clinical|biomedical|health|radiolog|patholog|patients?(?![a-z])", "医疗", "vertical"),
    (r"financ|banking|trading|accounting(?! for)", "金融", "vertical"),
    (r"legal|judicial", "法律", "vertical"),
    (r"materials|chemi|molecul|polymer|crystal|catalys|batter(?:y|ies)|resins?(?![a-z])|electrolyte", "材料/化学", "vertical"),
    (r"automotive|vehicles?(?![a-z])|autonomous driving", "汽车", "vertical"),
    (r"manufactur|industrial|semiconductor|chip design", "工业/制造", "vertical"),
    (r"autonomous driving|self-driving|end-to-end driving", "自动驾驶", None),
    (r"safety|safe ", "安全", None),
]
TAGS = [(re.compile(p, re.I), t, topic) for p, t, topic in TAGS]

# ---------------------------------------------------------------- schools
# Strong patterns: valid anywhere on page 1 (header, footnotes, emails).
# Weak patterns (bare words / acronyms): only trusted in the header (before "Abstract").
SCHOOLS = {
    "tsinghua": {
        "zh": "清华", "full_zh": "清华大学",
        "strong": re.compile(r"Tsinghua\s+Univ|清华大学|tsinghua\.edu\.cn|Tsinghua\s+Shenzhen|Shenzhen\s+International\s+Graduate\s+School,?\s+Tsinghua|Institute\s+for\s+AI\s+Industry\s+Research|Institute\s+for\s+Interdisciplinary\s+Information\s+Sciences", re.I),
        "weak": re.compile(r"(?<![A-Za-z])(?:Tsinghua|THU)(?![A-Za-z])"),
    },
    "pku": {
        "zh": "北大", "full_zh": "北京大学",
        "strong": re.compile(r"Peking\s+Univ|北京大学|pku\.edu\.cn|Peking\s+U\.", re.I),
        "weak": re.compile(r"(?<![A-Za-z])PKU(?![A-Za-z])|(?<![A-Za-z])Peking(?![A-Za-z])"),
    },
    "buaa": {
        "zh": "北航", "full_zh": "北京航空航天大学",
        "strong": re.compile(r"Beihang|Beijing\s+University\s+of\s+Aeronautics|北京航空航天大学|buaa\.edu\.cn", re.I),
        "weak": re.compile(r"(?<![A-Za-z])BUAA(?![A-Za-z])"),
    },
}
# strings that look like a school but are not
SCHOOL_FALSE = re.compile(r"Tsinghua[- ]Tencent|Peking\s+Union\s+Medical|Peking\s+Opera|Tsinghua\s+Dog|PKU-?MMD|PKU[- ]DAVIS|THUMOS|THUCNews|Tsinghua\s+Science\s+and\s+Technology", re.I)

OPENALEX_IDS = {  # OpenAlex institution ids (lineage) -> school key
    "I99065089": "tsinghua",
    "I20231570": "pku",
    "I82880672": "buaa",
}

VENUES = re.compile(r"(?<![A-Za-z])(CVPR|ICCV|ECCV|NeurIPS|ICLR|ICML|CoRL|RSS|ICRA|IROS|AAAI|IJCAI|ACL|EMNLP|NAACL|CHI|UIST|ITSC|T-RO|RA-L|TPAMI|IJRR|Science Robotics|AutomotiveUI)(?![A-Za-z])")

# ---------------------------------------------------------------- topic 3: on-device deployment & agents ("edge")
EDGE_TARGET = _rx([r"on-?device", r"edge (?:ai|inference|deployment|devices?|hardware|gpus?|platforms?|computing devices?)", r"edge-side",
                   r"embedded (?:gpus?|platforms?|devices?|hardware|systems?|boards?)", r"jetson", r"orin", r"npus?", r"snapdragon",
                   r"mobile (?:phones?|devices?|npus?|socs?|gpus?|platforms?)", r"smartphones?", r"microcontrollers?", r"mcus?",
                   r"resource-constrained (?:devices?|hardware|platforms?|robots?)", r"onboard (?:compute|inference|deployment|hardware)",
                   r"on-?board (?:compute|inference|deployment|hardware)", r"in-vehicle (?:chips?|compute|hardware|deployment|platforms?)",
                   r"automotive (?:chips?|socs?|hardware|platforms?)", r"vehicle (?:chips?|socs?)", r"local deployment", r"offline deployment",
                   r"consumer (?:gpus?|devices?|hardware)", r"wearables?", r"ai pcs?", r"laptops?"])
EDGE_EFF = _rx([r"quantiz\w*", r"low-?bit", r"int[48]", r"w4a\d+", r"w8a8", r"pruning", r"sparsit\w*", r"model compression", r"compress\w* (?:the )?models?",
                r"distill\w*", r"small (?:language |vision-language |multimodal )?models?", r"slms?", r"lightweight", r"tiny\w*",
                r"kv[- ]cache", r"speculative decoding", r"efficient inference", r"inference (?:acceleration|latency|speed|efficiency|cost)",
                r"latency", r"real-?time", r"throughput", r"memory footprint", r"energy[- ]efficien\w*", r"power consumption", r"tokens? per second",
                r"(?:\d+(?:\.\d+)?\s?(?:ms|hz|fps))", r"parameter-efficient", r"[0-9.]+\s?[mb] parameters?", r"deploy\w*"])
EDGE_NET_EXCLUDE = _rx([r"mobile edge computing", r"\bmec\b", r"offloading", r"wireless", r"spectrum", r"base stations?", r"6g", r"5g",
                        r"federated", r"blockchain", r"iot networks?", r"satellites?", r"channel estimation", r"beamforming"])
AGENT = _rx([r"agents?", r"agentic", r"assistants?", r"copilots?"])
AGENT_MEM = _rx([r"long-?term memory", r"memory (?:mechanisms?|modules?|systems?|banks?|management|architectures?|retrieval|consolidation|store|layer)",
                 r"persistent memory", r"episodic memory", r"agent memory", r"memory-augmented", r"cross-?session", r"lifelong (?:memory|personali[sz]ation)",
                 r"user memory", r"personal memory", r"memories", r"remember\w*", r"personali[sz]\w*"])
CROSS_DEVICE = _rx([r"cross-?device", r"multi-?device", r"device-?cloud", r"edge-?cloud", r"cloud-?edge", r"device collaboration",
                    r"phone[- ](?:car|vehicle)", r"smartphones? and (?:the )?(?:car|vehicle)s?", r"(?:car|vehicle)s? and smartphones?", r"handoff", r"hand-off"])
# on-device papers must be about the kind of model worth deploying in a car / robot / phone (not generic tiny CV apps)
EDGE_MODEL = _rx([r"llms?", r"slms?", r"vlms?", r"vlas?", r"mllms?", r"language models?", r"vision-language\w*", r"multimodal", r"transformers?",
                  r"foundation models?", r"moe", r"mixture-of-experts", r"agents?", r"agentic", r"assistants?", r"speech", r"asr", r"voice",
                  r"polic(?:y|ies)", r"diffusion", r"world models?", r"kv[- ]cache", r"decoding", r"vlns?", r"action (?:chunks?|flows?|experts?|models?)"])

# ---------------------------------------------------------------- topic 4: vertical / domain-specific model training ("vertical")
# A paper needs ALL of: a model signal (LLM / VLM / foundation model ...), a core training signal (continued pre-training,
# SFT, LoRA/PEFT, RLHF/DPO/GRPO, distillation, data recipes ... in the title or mentioned repeatedly) and a core
# vertical/domain signal (medical, finance, legal, materials/chemistry, science, industry, automotive ...).
# Generic LLM-training papers without a domain, and domain papers that only evaluate / prompt a model, are left out.
VERT_MODEL = _rx([r"llms?", r"large language models?", r"(?:small |domain |medical |pre-?trained )?language models?", r"slms?", r"vlms?", r"mllms?",
                  r"lvlms?", r"vision-language models?", r"multimodal (?:large )?(?:language )?models?", r"foundation models?", r"large models?",
                  r"\w*bert", r"gpt-?\w*", r"qwen\w*", r"llama\w*", r"deepseek\w*", r"(?:generative|pre-?trained) transformers?", r"chat\s?models?"])
VERT_TRAIN = _rx([r"continu(?:ed|al) pre-?train\w*", r"domain-?adaptive pre-?train\w*", r"further pre-?train\w*", r"dapt",
                  r"pre-?train\w* (?:from scratch|on (?:a |the )?(?:large[- ]scale |curated |domain[- ]specific |in-domain )?(?:corp(?:us|ora)|tokens))",
                  r"\d+(?:\.\d+)?\s?[bmt] tokens",
                  r"(?:supervised )?fine-?tun\w*", r"sft", r"instruction[- ]tun\w*", r"instruction-following data", r"post-?train\w*",
                  r"lora", r"qlora", r"peft", r"parameter-efficient\w*", r"adapter[- ]tuning", r"low-rank adaptation",
                  r"rlhf", r"rlaif", r"rlvr", r"dpo", r"grpo", r"preference (?:optimi[sz]ation|alignment|tuning|data)",
                  r"reinforcement learning (?:from|with) (?:human|ai|verifiable|feedback)\w*", r"reinforcement fine-?tuning",
                  r"knowledge distill\w*", r"distill\w*", r"model merging",
                  r"(?:training|tuning|instruction|sft|pre-?training) (?:corp(?:us|ora)|recipes?|mixtures?)",
                  r"data (?:recipes?|curation|mixtures?|synthesis)", r"synthetic (?:training |instruction )?(?:data|corp(?:us|ora)|instructions)",
                  r"full-?parameter (?:training|fine-?tuning)", r"self-supervised pre-?train\w*",
                  r"domain-?adapted", r"(?:incremental|continual|domain[- ]specific|domain[- ]adaptive) training",
                  r"adapt(?:ing|ed)? (?:\w+[- ])?(?:llms?|vlms?|mllms?|language models?|foundation models?)"])
# weak training cues: count only next to a strong one
VERT_TRAIN_WEAK = _rx([r"trained (?:on|with)", r"(?:we|is|are|was|were) (?:further )?(?:trained|train)", r"training (?:data(?:sets?)?|recipe|strategy|framework|stages?|pipeline)",
                       r"domain adaptation", r"curriculum learning", r"multi-stage training", r"two-stage training", r"ppo", r"reward models?",
                       r"reinforcement learning", r"pre-?train\w*", r"adapt(?:ed|ing|ation) (?:the |a |an )?(?:pre-?trained |general[- ]purpose |base )?(?:models?|llms?|vlms?)"])
VERT_TRAINFREE = _rx([r"training-free", r"without (?:any )?(?:additional |further )?(?:re-?)?training", r"without fine-?tuning", r"no fine-?tuning", r"zero-shot prompting", r"prompt engineering"])
VERT_GENERIC = _rx([r"domain-specific", r"domain-speciali[sz]ed", r"domain[- ]adapted", r"speciali[sz]ed domains?", r"vertical (?:domains?|industr\w*|fields?|scenarios?|applications?|models?)",
                    r"industry-specific", r"industr(?:y|ial) (?:domains?|applications?|scenarios?|settings?|models?|data)", r"knowledge-intensive domains?",
                    r"professional domains?", r"expert domains?", r"high-stakes domains?", r"domain (?:experts?|knowledge|corp(?:us|ora)|data|llms?|models?)",
                    r"in-domain", r"downstream domains?", r"target domains?"])
VERT_DOMAIN = _rx([
    # medicine / health / life science
    r"medical", r"medicine", r"clinical", r"clinicians?", r"biomedical", r"healthcare", r"health", r"radiolog\w*", r"patholog\w*", r"surgical(?! (?:fine-?tun\w*|edit\w*|precision|interventions?|updates?|modifications?))", r"surgery",
    r"patients?", r"veterinar\w*", r"ehrs?", r"electronic health records?", r"dental", r"ophthalm\w*", r"oncolog\w*", r"cardi(?:ac|ology)", r"psychiatr\w*",
    r"pharma\w*", r"drug discovery", r"genom\w*", r"proteins?", r"molecul\w*", r"biolog(?:y|ical)", r"single-cell", r"ecgs?", r"eegs?", r"x-rays?", r"ct (?:scans?|volumes?|images?)", r"mri",
    # finance / law / business
    r"financ\w*", r"banking", r"accounting(?! for)", r"insurance", r"trading", r"stocks?", r"economic\w*", r"legal", r"judicial", r"court", r"statut\w*", r"tax",
    r"e-?commerce", r"retail", r"customer service", r"advertis\w*",
    # science / materials / chemistry
    r"chemistry", r"chemical\w*", r"materials? (?:science|discovery|design|properties|informatics|data|generation)", r"polymers?", r"crystal\w*", r"catalys\w*",
    r"materials", r"alloys?", r"batter(?:y|ies)", r"electrolytes?", r"ionic conduct\w*", r"atomistic", r"interatomic potentials?", r"density functional theory", r"dft",
    r"resins?", r"composites?", r"dielectrics?", r"formulations?", r"coatings?", r"semiconductor materials", r"scientific", r"(?<!statistical )physics", r"astronom\w*", r"quantum chemistry", r"geoscience", r"earth (?:science|observation)",
    r"climate", r"weather", r"remote sensing", r"satellite imagery", r"ocean\w*", r"agricultur\w*", r"crops?",
    # industry / engineering
    r"automotive", r"vehicles?", r"autonomous driving", r"manufacturing", r"industrial", r"semiconductors?", r"chip design", r"eda", r"circuit design", r"(?:analog|digital|integrated) circuits?", r"verilog",
    r"telecom\w*", r"power (?:grids?|systems?)", r"energy (?:sector|industry|systems?)", r"aerospace", r"aviation", r"maritime", r"mining", r"petroleum", r"oil and gas",
    r"construction", r"cybersecurity", r"education\w*", r"tutoring",
])
# "<domain> LLM / foundation model" style phrases: a strong vertical signal on their own
VERT_DOMAIN_MODEL = re.compile(r"(?<![a-z0-9])(?:domain-specific|domain-speciali[sz]ed|domain-adapted|vertical|industr(?:y|ial)|medical|clinical|biomedical|"
                               r"health(?:care)?|radiology|patholog\w*|surgical|financial|finance|legal|law|chemistry|chemical|materials?|molecular|protein|scientific|"
                               r"automotive|driving|manufacturing|telecom\w*|agricultur\w*|geoscience|climate|weather|earth|ocean|education\w*|e-?commerce|chip|eda|"
                               r"cyber-?security)[- ](?:(?:large|small|multimodal|vision-language|language|foundation|reasoning|domain|expert)[- ])*"
                               r"(?:llms?|slms?|vlms?|mllms?|lvlms?|gpts?|(?:large|small|multimodal|vision-language|language|foundation|reasoning) models?)(?![a-z0-9])", re.I)
VERT_OWN = _rx([r"we", r"our", r"ours", r"propose[sd]?", r"introduce[sd]?", r"present(?:s|ed)?", r"develop(?:s|ed)?", r"releases?d?", r"build(?:s)?"])
VERT_NOTRAIN_TITLE = _rx([r"prompt(?:ing| optimi[sz]ation| engineering)", r"retrieval-augmented", r"rag", r"decoding", r"probes?", r"probing", r"circuits?", r"interpretab\w*", r"mechanistic",
                          r"misalignment", r"hallucination detection", r"routers?", r"routing", r"cascades?", r"triage", r"quantization", r"unlearning",
                          r"watermark\w*", r"jailbreak\w*", r"membership inference", r"fingerprint\w*"])
VERT_BENCH_TITLE = _rx([r"benchmark\w*", r"survey", r"review", r"position", r"evaluat\w*", r"audit\w*", r"case study", r"comparative", r"validat\w*", r"lessons"])
