"""Everyday words and the words LaneSure's documents use for the same thing, in English and Hinglish.

The keyword search finds only words that are printed in the documents. This table adds the printed word next to the
everyday one; nothing is removed. It describes language, not rules: it holds no amounts, no answers and no clause numbers."""
import re

# words of conversation that say nothing about the subject, but are rare in documents and so would count heavily
FILLER = set("""i'm im you your yours me my mine we us our ours he she him his her they them their someone somebody anyone nobody something anything
get got gets getting have has had having go goes going went come came want wants like just also really simply actually please tell let still
again there here then now one ones off out up down so but if when where whose who whom which why about any some all am would should could
might may must yesterday today tomorrow day s t re ve ll don doesn didn isn won happen happens thing things way back once since
ka ki ke ko se ne hai hain ho hua hui gaya gayi tha thi raha rahi mein main mera meri mujhe hum aap kya kisi bhi par pe uska uski uske usme
de di do diya diye sakta sakti sakte hoon hoga hogi jab tab toh to ya aur ab wala wali""".split())

WORDS = {      # everyday word or phrase (a regular expression) -> words the documents print
    # cover and exceptions
    r"drunk|drinking|drank|beers?|whisky|sharab|daru|peene|nasha|nashe": "influence alcohol driver",
    r"(no|without|not have|bina|invalid) (a |an |any )?(driving )?(licen[cs]e|permit)|licen[cs]e nahi": "valid driving licence hold person",
    r"permit": "licence", r"taxi|cab|uber|ola|deliver(y|ies)?|parcels?|passengers for money|rent(ed|ing)?": "hire reward used",
    r"rally|race|raced|racing|track day": "racing speed testing",
    r"gearbox|clutch|stopped working|broke by itself|wore out|worn out|kharab": "mechanical electrical breakdown failure wear tear",
    r"already there|before i (bought|signed|joined|took)|old (dent|damage|scratch)|pehle se": "damage existed before commencement policy",
    r"waterlogged|flooded|drowned|water got in|baadh|paani|pani|barish|baarish": "flood water entering engine",
    r"tree|hail|wind": "storm external means", r"protest|mob|vandal\w*": "riot strike malicious act", r"set fire|burn(t|ed)? down|aag": "fire explosion",
    r"pedestrian|injured (a|someone)|hurt (a|someone)|other (car|person)('s)?": "third-party legal liability bodily injury",
    r"motor seized|seized": "engine hydrostatic",
    # money
    r"price|worth|value|keemat": "cost value idv", r"fix(ed|ing)? (the|my|a) \w+|fixing|mend|marammat": "repair",
    r"kaatega|katega|katenge|knocked off|taken? off|cut for|will be cut|older-car reduction|reduced for the age|lose value|ghisai": "depreciation deducted rate schedule",
    r"i (must|have to|always|agreed to) (pay|bear)|pay (extra )?myself|first slice|(part|share) of (each|every) (bill|claim)|fixed amount": "compulsory voluntary deductible",
    r"zero dep\w*|nil dep\w*|zero-dep": "nil depreciation add-on", r"nuts?|bolts?|screws?|engine oil|coolant": "consumables",
    r"ceiling|the most|maximum|cap|zyada se zyada": "limit up to",
    r"payouts?|big sums?|paid out|pay out": "payment payable amount", r"refund(ed)?": "reimbursed reimburses",
    r"lakhs?": "payable amount", r"paisa|paise|cash|my money|money": "payable settles claim",
    r"(when|how (soon|quickly|fast)|kab).{0,40}(money|cash|paid|paisa|paise)|(money|cash|paisa|paise).{0,30}(when|kab)": "settles within days receiving last document",
    r"written off|write-?off|totalled|beyond repair|almost as much as (it|the car)|more than the car|keemat se zyada|scrapped": "constructive total loss idv repair exceeds",
    r"wreck|remains": "salvage", r"lender|bank that|loan": "financier",
    # bonus
    r"(renewal|no-?accident|no-?claims?|safe driving) discount|discount": "no claim bonus ncb renewal", r"(made|had) no claims|without a claim|claim-free": "claim-free policy years ncb",
    r"sell(ing)?|sold|bech\w*": "sale vehicle carried",
    # people and actions
    r"sign(ed)? off|signature|say yes|has to agree|green light": "approves approval authority", r"senior|boss|supervisor": "claims manager referred",
    r"inspector|someone (has|have) to (go and )?(see|look)": "surveyor physical survey", r"inspector.{0,30}sent|sent out|send out": "survey assigned",
    r"pictures?|photos?|images?": "photographs photo assessment", r"workshops?": "garage", r"garage worker\w*|mechanic'?s? time": "labour",
    r"(garage|workshop) paid directly|pay the garage|paid directly": "cashless network garage",
    r"not on your list|any (workshop|garage)|kisi bhi garage": "network garage cashless reimbursement",
    r"respray\w*|repaint\w*": "painting labour rate", r"small town": "tier 3", r"big cit(y|ies)": "metro city",
    r"truck|recovery (van|truck|vehicle)|dragged|towed|tow|breakdown van|carried it away": "towing tow",
    r"crash(ed)?|smash(ed)?|bump(ed)?|hit (a|the)": "collision accident",
    # time, reporting, complaints
    r"(tell|told|call|called|phone|inform|batana|batana|batau|report)( you| us| karna| padega)*.{0,25}(crash|accident|week|days?|about it|ghante|time)|(by when|kitne (din|ghante)).{0,40}(tell|call|phone|batana|report)|extra time to tell": "intimate intimation within hours loss",
    r"reported .{0,15}late|(days?|weeks?) late|forgot to (call|tell|report)": "late intimation referred",
    r"how (often|regularly)|nobody calls|not heard|heard nothing|hear from you|anything new|nothing new": "update customer every hours open",
    r"unhappy|appeal\w*|challenge|complain\w*|grumbl\w*|angry|shikayat|khush nahi": "grievance complaint",
    r"sort (it|this) out|jawab": "resolves within days", r"disagree|next step|go to next|aage kisse|not happy with (the|your) (answer|reply)": "not satisfied escalated grievance officer",
    r"middle of the night|(at |around )?(11|12|1|2|3|4) (in the morning|at night|am)|midnight|raat": "night-time loss",
    r"kilomet(re|er)s|kms?|mileage|meter shows": "odometer reading km",
    # papers and records
    r"papers?|kaagaz|kagaz|paperwork": "documents certificate", r"(rc|papers?|registration).{0,40}(burnt|lost|missing|kho|jal|gone|lender|bank)|lost.{0,20}(rc|papers)": "original registration certificate lost digilocker certified copy",
    r"number plates?|licen[cs]e plates?": "registration plate", r"identity papers|id proof": "pan address proof kyc", r"national id\w*": "aadhaar",
    r"blurr\w*|can'?t (be )?read|cannot (be )?read|too faint|unclear": "cannot be read illegible fresh copy",
    r"crossed out|scratched out|scored out": "struck through corrected figure initialled", r"red-?lined?|marked-?up|edits": "tracked change proposal",
    r"leaflets?|flyers?|adverts?|ads?": "brochure", r"rulebook|contract": "governing wording", r"rivals?|competitors?": "another insurer compare",
    r"suspicious|fishy|fake|cheat\w*": "fraud signals flag", r"settlement form": "discharge voucher", r"stored|kept for": "kept years",
    r"after an accident|sab kaagaz|what should i send|which papers": "documents needed claim form",
    # parts
    r"windscreens?|windshields?|sheesha|window": "glass", r"steel|doors?|bonnet|metal": "metal parts vehicle age", r"tyres?|batter(y|ies)": "tyres tubes batteries",
    r"bumpers?|headl(?:amps?|ights?)|tail ?l(?:amps?|ights?)|fog ?l(?:amps?|ights?)|grill?e?|mirrors?": "plastic parts",
    r"deduct(?:ed|ion)? (?:for|on|from) (?:a |an |the |my )?\w+": "depreciation rate schedule parts replaced",
    r"(?:which|what) (?:documents?|papers?|paperwork)|documents? (?:must|should|do i|does|to submit|are needed|needed|required)": "documents needed claim form driving licence registration certificate repair invoice",
    r"depreciation (?:applies|rate|on|for)|rate of depreciation": "depreciation schedule parts replaced",
    r"how long .{0,30}\b(?:pay|settle|paid)|take to (?:pay|settle)": "settles admissible claim within days receiving last document",
    r"who (?:can|may|is allowed to) (?:call|ask|speak|talk|enquire)|(?:brother|sister|wife|husband|friend|son|daughter|father|mother|uncle) (?:can |may )?(?:call|ask)": "discusses claim only policyholder person authorised in writing",
    r"status (?:of )?(?:\w+ )?mean|(?:intimated|surveyed|assessed|approved|settled|referred) mean": "claim statuses reported surveyed assessed approved settled rejected referred",
    r"which (?:one )?(?:applies|wins|counts|is right)|differ|conflict|contradict\w*": "prevails",
    r"gaadi": "vehicle", r"reported|report a loss": "intimate intimation", r"badal\w*": "replaced", r"purani|old car": "vehicle age", r"driv(e|es|er|ing) by|chala\w*": "driven driver",
}
WORDS = [(re.compile(rf"\b(?:{a})\b", re.I), b) for a, b in WORDS.items()]


def add_document_words(text):
    """The question, with the printed words added once each."""
    extra = dict.fromkeys(w for pattern, words in WORDS if pattern.search(text) for w in words.split())
    return text + " " + " ".join(extra)


def without_filler(text):
    return " ".join(w for w in re.findall(r"[\w-]+", text.lower()) if w not in FILLER)
