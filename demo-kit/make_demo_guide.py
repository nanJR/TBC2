"""Build demo-kit/TBC2-Demo-Guide.pdf: the demo script plus the questions evaluators may ask.

    uv run --with reportlab==5.1.0 python demo-kit/make_demo_guide.py

All content lives in this file (FEATURES, TOUGH, NUMBERS...), so the guide is updated by
editing text here and running it again. Facts quoted here were checked in the project
(see data/README.md and docs/) or come from the sources listed at the end of the PDF.
Where something is our own design choice rather than a government rule, it says so.
"""

import math
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    Flowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUT = Path(__file__).resolve().parent / "TBC2-Demo-Guide.pdf"
TEAL = colors.HexColor("#1d7a5a")
MINT = colors.HexColor("#e9f5ef")
INK = colors.HexColor("#16201c")
MUTED = colors.HexColor("#5f6b66")
AMBER = colors.HexColor("#b45309")
SITE = "https://tbc-2.vercel.app"

# DejaVu Sans has ₹, →, ≥ and other symbols the built-in PDF fonts lack.
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
pdfmetrics.registerFont(TTFont("Sans", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("Sans-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans", boldItalic="Sans-Bold")

S = {
    "title": ParagraphStyle("title", fontName="Sans-Bold", fontSize=26, leading=31, textColor=INK, alignment=TA_CENTER),
    "subtitle": ParagraphStyle("subtitle", fontName="Sans", fontSize=12.5, leading=17, textColor=MUTED, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName="Sans-Bold", fontSize=17, leading=22, textColor=TEAL, spaceBefore=4, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="Sans-Bold", fontSize=12.5, leading=16, textColor=INK, spaceBefore=10, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Sans", fontSize=9.5, leading=13.5, textColor=INK, spaceAfter=4),
    "small": ParagraphStyle("small", fontName="Sans", fontSize=8.5, leading=12, textColor=MUTED, spaceAfter=3),
    "label": ParagraphStyle("label", fontName="Sans-Bold", fontSize=8, leading=11, textColor=TEAL, spaceAfter=1),
    "q": ParagraphStyle("q", fontName="Sans-Bold", fontSize=9.5, leading=13, textColor=INK, spaceBefore=5, leftIndent=0),
    "a": ParagraphStyle("a", fontName="Sans", fontSize=9.2, leading=13, textColor=INK, leftIndent=10, spaceAfter=3),
    "cell": ParagraphStyle("cell", fontName="Sans", fontSize=8.6, leading=11.5, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="Sans-Bold", fontSize=8.6, leading=11.5, textColor=INK),
}

T2 = "TBC<super>2</super>"


def p(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text.replace("TBC²", T2), S[style])


# ---------------------------------------------------------------- logo


class Logo(Flowable):
    """The TBC² mark (components/logo.tsx), drawn from the same shapes: viewBox 4 4 100 96."""

    def __init__(self, size: float, colour=TEAL):
        super().__init__()
        self.size, self.colour = size, colour
        self.width, self.height = size * 100 / 96, size

    def draw(self):
        c, k = self.canv, self.size / 96
        X = lambda x: (x - 4) * k  # noqa: E731
        Y = lambda y: (100 - y) * k  # noqa: E731  (SVG y points down, PDF y points up)

        c.setStrokeColor(self.colour)
        c.setFillColor(self.colour)
        c.setLineCap(0)
        c.setLineJoin(0)

        def polyline(points, width):
            c.setLineWidth(width * k)
            path = c.beginPath()
            path.moveTo(X(points[0][0]), Y(points[0][1]))
            for x, y in points[1:]:
                path.lineTo(X(x), Y(y))
            c.drawPath(path, stroke=1, fill=0)

        def arc(cx, cy, r, a0, a1, steps=60):
            return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
                    for a in [a0 + (a1 - a0) * i / steps for i in range(steps + 1)]]

        polyline(arc(50, 52, 38, 42, 318, 120), 7)  # the C, open at the right
        tri = c.beginPath()  # arrowhead on the C's lower end
        tri.moveTo(X(83.44), Y(82.11))
        tri.lineTo(X(84.93), Y(70))
        tri.lineTo(X(73.04), Y(72.75))
        tri.close()
        c.drawPath(tri, stroke=0, fill=1)
        polyline([(78.24, 26.57), (96.24, 26.57)], 5)  # base of the ²
        c.setLineWidth(5 * k)
        two = c.beginPath()
        two.moveTo(X(83.24), Y(15.57))
        two.curveTo(X(83.24), Y(12.07), X(86.04), Y(10.07), X(89.24), Y(10.07))
        two.curveTo(X(92.64), Y(10.07), X(95.24), Y(12.27), X(95.24), Y(15.57))
        two.curveTo(X(95.24), Y(19.07), X(92.24), Y(21.57), X(81.24), Y(26.57))
        c.drawPath(two, stroke=1, fill=0)
        polyline([(32, 34), (62, 34)], 6)  # T bar
        polyline([(44, 34), (44, 73)], 6)  # T stem
        polyline([(49.5, 42), (58, 42)] + arc(58, 47.25, 5.25, -90, 90)[1:] + [(54, 52.5)], 6)  # B top
        polyline([(54, 52.5), (58.5, 52.5)] + arc(58.5, 58.75, 6.25, -90, 90)[1:] + [(49.5, 65)], 6)


# ---------------------------------------------------------------- content

QUICK = [
    ["Website", SITE],
    ["API status", f"{SITE}/api/status  →  {{\"status\":\"ok\"}}"],
    ["Pharmacist (Counter)", "counter.hanur@example.com"],
    ["ASHA (ASHA Portal)", "asha.hanur@example.com"],
    ["Admin (both portals)", "coordinator.tbc2@example.com"],
    ["Passwords", "services/api/.env (never in git or in this PDF)"],
    ["Test files", "demo-kit/media/ (build: demo-kit/build_demo_kit.py) and demo-kit/test-files/"],
]

ABHA = [
    ["91-5528-7340-1196", "Male, 45 · diabetes, smoker", "Main presumptive-TB journey"],
    ["91-6043-2817-5502", "Female, 63 · past TB, underweight (+ over 60)", "High-risk group with no symptoms"],
    ["91-7712-0459-8834", "Female, 34 · HIV on ART", "Any cough counts if vulnerable"],
    ["91-3386-9021-4470", "Male, 28 · no history", "Low risk / cough false alarm"],
    ["91-0000-0000-0000", "not on record", "\"No record found\""],
]

FILES = [
    ["cough-1_TB_high-96.wav", "TB", "96%, High", "Refer for chest X-ray"],
    ["cough-2_TB_high-67.wav", "TB", "67%, High", "Refer for chest X-ray (NAAT with a symptom)"],
    ["cough-3_TB_moderate-44.wav", "TB", "44%, Moderate", "Ticks decide"],
    ["cough-4_TB_missed-1.wav", "TB", "1%, Low", "Model missed it: symptoms still send to NAAT"],
    ["cough-5_notTB_low-7.wav", "not TB", "7%, Low", "No referral"],
    ["cough-6_notTB_false-alarm-91.wav", "not TB", "91%, High", "False alarm: X-ray settles it"],
    ["xray-1/2/3 (TB, JU-TB)", "TB", "100% / 93% / 91%", "NAAT"],
    ["xray-4/5/6 (normal, JU-TB)", "normal", "0% / 0% / 1%", "Clear"],
    ["xray-7 (Shenzhen TB)", "TB", "99%", "NAAT"],
    ["xray-8 (Shenzhen TB)", "TB", "20%", "Model missed it: NAAT still decides"],
    ["xray-9 (Shenzhen normal)", "normal", "97%", "False alarm: another hospital"],
    ["xray-10 (Shenzhen normal)", "normal", "29%", "Clear"],
    ["error_silent-recording.wav", "—", "—", "\"Too short or too quiet\""],
    ["error_not-audio.wav", "—", "—", "\"Could not read the cough file\""],
    ["error_colour-photo.jpg", "—", "—", "\"Colour photo, not an X-ray\" (ASHA X-ray step)"],
]

SCENARIOS = [
    ("A. Presumptive TB, full journey (main demo, ~4 min)",
     "Counter: ABHA 91-5528-7340-1196 + consent → Fetch History; tick Cough > 2 Weeks; upload cough-2 "
     "→ 67% High, Refer for NAAT Test; contact consent → Forward to ASHA; show Print Referral Slip. "
     "ASHA: open the case → Reached → Sputum Sent to TB Unit → book van → upload xray-2 (93%, heatmap shows) → Get Combined "
     "Risk Score (fused chance ~69%, High Priority, sums shown) → NAAT MTB Detected, RR Not Detected → Start Treatment → Open Patient → Today's Dose: Taken → "
     "IsoScreen (INH Detected, 12 h)."),
    ("B. Cough false alarm settled by the X-ray (~2 min)",
     "ABHA 91-3386-9021-4470, no symptoms, cough-6 → 91% High, Refer for Chest X-Ray → forward. ASHA: Reached "
     "→ book van → xray-4 (0%) → Combined (~4%, Routine) → No Referral Needed → Close Case: X-Ray Clear."),
    ("C. High-risk group, drug-resistant TB (~2 min)",
     "ABHA 91-6043-2817-5502, no symptoms, cough-5 (7% Low) → still Refer for Chest X-Ray (high-risk group). "
     "ASHA: Reached → Sputum → van → van reading Abnormal → Combined (NAAT) → MTB Detected, RR Detected → DR-TB "
     "centre note → Start Treatment → patient shows a DR-TB regimen and no IsoScreen."),
    ("D. Symptoms always win (~1 min)",
     "No ABHA (age 30, Female). Tick Fever. Upload cough-4 → 1% Low, but Refer for NAAT Test."),
    ("E. Vulnerable person, short cough (~1 min)",
     "ABHA 91-7712-0459-8834 (HIV). Tick only Cough < 2 Weeks → Refer for NAAT Test."),
    ("F. Low risk, dismissed (~30 s)",
     "ABHA 91-3386-9021-4470, no symptoms, cough-5 → No Referral Needed → Dismiss: Low Risk, No Symptoms."),
    ("G. ASHA follow-up details (~2 min)",
     "Not Reached twice → \"Not Reached, 2 Tries\"; NAAT Inconclusive → asks for a new sample; open a red patient "
     "in Likely to Stop Treatment (reasons, ladder, IsoScreen INH Not Detected); Approve one TBC² suggestion, "
     "Reject another."),
    ("H. Errors handled cleanly (~1 min)",
     "Silent and not-audio files at the counter; ABHA without consent (button stays off) and an unknown number; "
     "colour photo at the ASHA X-ray step."),
    ("I. Roles, security and design (~1 min)",
     "ASHA sees only the ASHA Portal tab (/counter sends her back); admin sees both; sign out returns home; "
     "/login has Back; dark mode; phone layout (F12 → Ctrl+Shift+M)."),
    ("J. The TBC² agent and the blind-spot map (~2 min)",
     "ASHA: Suggested by TBC² → Ask TBC² for New Suggestions → up to 5 new pending cards (\"N patients already have "
     "one waiting\") → approve one. Scroll down to Karnataka TB Blind Spots: Chamarajanagar is at 70% of the state "
     "rate (red); click Kodagu (46%) and Raichur (169%)."),
    ("K. Honest failure on another hospital (~1 min)",
     "Any case at the X-ray step: upload xray-9 (Shenzhen, normal) → 97%: a false alarm. Say: 0.99 on the same source, "
     "0.69 on Shenzhen, so NAAT always confirms and the rules stay in charge."),
]

# Each feature: (name, what it does, how to show it, [(question, answer), ...])
FEATURES = [
    ("The overall idea", "A pharmacist or local practitioner screens people at the counter; an ASHA follows up "
     "everyone at risk through X-ray, NAAT and treatment; TBC² then helps keep patients on treatment.", "Home page → both portals.", [
        ("Why start at a pharmacy counter?", "In India many people with a cough go first to a chemist or an informal "
         "provider, not a government clinic. The National TB Elimination Programme (NTEP) already asks chemists and "
         "private practitioners to identify people with chest symptoms and refer them; a Patna pharmacy pilot did "
         "exactly this. TBC² gives the counter a 2-minute structured check and a referral that is tracked."),
        ("Why an ASHA, and not send people straight to the PHC?", "People are often lost between being referred and "
         "being tested (a rural Bihar study on pre-diagnostic loss; 22% pre-treatment loss in Chennai). The ASHA is the "
         "programme's community link: she can contact the person, collect sputum, take them to the X-ray van and later "
         "support treatment."),
        ("What problem do you solve that Ni-kshay doesn't?", "Ni-kshay records notified patients. TBC² works before "
         "notification (finding and testing people) and adds a dropout-risk view and suggested next steps for the ASHA. "
         "It is a coordination layer, not a replacement; we never connect to Ni-kshay."),
        ("Why the name TBC²?", "TB Care Coordinator, \"squared\" for the two portals and the two checks (cough and "
         "X-ray). The logo's C is a circular arrow: the cycle of care from screening to cure."),
     ]),
    ("ABHA history lookup", "With the person's consent, the counter fetches age, sex, district and medical history "
     "from an ABHA number. Anything can still be edited by hand.", "Scenario A, step 1.", [
        ("Why ABHA?", "It is India's 14-digit health ID (Ayushman Bharat Digital Mission). Pulling history (diabetes, HIV, "
         "past TB) avoids missing high-risk people and saves typing at a busy counter."),
        ("Is it connected to ABDM?", "No. It is simulated with four synthetic records. A real integration needs ABDM "
         "registration as a health information user and the consent manager flow."),
        ("Why the consent tick?", "ABDM shares records only with the person's consent for a stated purpose, and the "
         "Digital Personal Data Protection Act 2023 (Rules notified November 2025) requires specific, purpose-limited "
         "consent. Without the tick the button stays off and the API refuses (403)."),
        ("Do you store the ABHA number?", "No. Only a keyed hash (HMAC-SHA256) and the last four digits are kept; that is "
         "data minimisation."),
        ("What if the person has no ABHA?", "Uptake is low in rural areas (about 3% in one Bhopal/Raisen study). ABHA is "
         "optional; everything can be entered by hand."),
     ]),
    ("Symptoms and risk groups", "The practitioner ticks symptoms and history; the rules decide the next step.",
     "Scenarios D and E.", [
        ("Why these symptoms?", "They are the presumptive-TB symptoms used in the TB Mukt Bharat Abhiyaan: cough, fever, "
         "night sweats, weight loss, coughing blood, chest pain, breathlessness, loss of appetite, fatigue, swollen glands."),
        ("Why does cough need 2 weeks, but not for some people?", "Cough of 2 weeks or more is the programme's standard. "
         "For vulnerable people (over 60, diabetes, HIV, past TB, contacts, smokers, alcohol use, underweight) any "
         "cough counts, so the rules treat a short cough as presumptive TB for them."),
        ("Why do symptoms override the AI?", "Programme rules come first: anyone with symptoms goes for a NAAT. Our models "
         "can add a referral but can never cancel one, so a weak model can't stop someone being tested."),
     ]),
    ("Cough analysis", "A cough recording (upload or record) gives a cough risk score and band.", "Scenarios A, B, D.", [
        ("Why cough sounds?", "A cough recording needs only a phone, and TB coughs carry acoustic patterns. Teams "
         "worldwide are working on it (CODA TB DREAM Challenge; Wadhwani AI's Cough Against TB with the Central TB "
         "Division, 122,000+ people screened)."),
        ("How accurate is your cough model?", "Honestly, weak: AUROC 0.67 on clinic-only TBscreen recordings "
         "(cross-validated). For comparison, CODA cough-only models reached 0.69–0.74 and dropped to about 0.48–0.62 on "
         "outside data. That is why ours may only add an X-ray, never a NAAT."),
        ("Why not use the 0.89 you got on the full test set?", "That set mixes clinic coughs with home recordings that are "
         "all healthy (Coswara). A model can learn \"home recording = healthy\"; our shortcut check scored 0.99, so the "
         "mixed number is inflated. We quote the clinic-only number."),
        ("Why upload instead of record?", "Uploading lets us demonstrate with real research recordings; recording at the "
         "counter is also available. Both become a 16 kHz WAV in the browser."),
        ("What about background noise at a pharmacy?", "Real problem: models degrade in noise. The API rejects clips that "
         "are too short or quiet, and the guide asks for 3+ coughs in a quiet spot. A proper noise check is planned."),
        ("Are the recordings stored?", "No. Uploads are scored in memory and discarded; only the score is saved."),
        ("What's next for cough?", "Retrain on CODA TB (1,105 patients with clinical data) once access is approved, and "
         "combine cough with symptoms, which met the challenge target in CODA."),
     ]),
    ("Risk score and bands", "Each score is shown as a percentage and a band: Low, Moderate, High.", "Any screening.", [
        ("What does 67% mean? A 67% chance of TB?", "No, it is not a probability. Each model's own threshold is "
         "stretched to 50%, so above 50% means \"past this model's alert line\". It makes cough and X-ray scores "
         "comparable."),
        ("Why bands?", "A practitioner needs a quick, clear signal: Low (under 35%), Moderate (35–50%), High (50% and "
         "above, i.e. past the threshold)."),
     ]),
    ("Recommended action", "Refer for NAAT Test, Refer for Chest X-Ray, or No Referral Needed, with the reasons.",
     "Scenarios A–F.", [
        ("How is the action decided?", "Rules, in order: symptoms (or an X-ray flag) → NAAT; otherwise a high-risk group or "
         "a flagged cough → X-ray; otherwise no referral. These follow NTEP / TB Mukt Bharat, not the AI."),
        ("Why can't the cough model send someone to NAAT?", "Its accuracy is too low to justify a lab test on its own. An "
         "X-ray is low-harm extra checking, so the cough is only allowed to add that."),
     ]),
    ("Manual forward and dismiss", "The practitioner decides: Forward to ASHA (with contact consent) or Dismiss with "
     "a reason.", "Scenarios A and F.", [
        ("Why not forward automatically?", "A person should decide. The practitioner sees the whole situation (person "
         "already on treatment, refuses, referred elsewhere). Every decision is recorded with a reason."),
        ("Why a second consent?", "Sharing someone's details with an ASHA is a new purpose; DPDP requires consent per "
         "purpose."),
        ("Can a decision be changed?", "No. Forward or dismiss happens once (a second attempt returns an error), which "
         "keeps the record trustworthy."),
     ]),
    ("Referral slip", "A printable slip with the reasons, what happens next and the TB helpline.", "Scenario A.", [
        ("Why print anything?", "Many people have no smartphone; a paper slip helps at the van or PHC."),
        ("Why does it never say \"you have TB\"?", "A screen only finds people who need a test; only a NAAT confirms TB. "
         "It shows the Ni-kshay Sampark helpline 1800-11-6666."),
     ]),
    ("Suggested by TBC²", "Next steps drafted for the ASHA (call, home visit, IsoScreen test, side-effect review). "
     "Nothing happens until she approves.", "Scenario G.", [
        ("Why must the ASHA approve?", "Human in the loop: TBC² drafts, a person decides. A decision is final and "
         "recorded."),
        ("Is this AI?", "It is an agent built with LangGraph: five steps (gather this week's risk → triage who needs a "
         "step → draft → safety guard → save as pending). The step and wording come from fixed rules ordered by urgency "
         "(side effects first, then missed doses, then a spot check), so it needs no outside service. A language model "
         "could later rewrite only the wording (e.g. Kannada); the guard still checks every word."),
        ("What stops the agent doing something wrong?", "It can only create pending suggestions, at most 5 per run, never "
         "a second one for a patient who already has one waiting, and the guard drops anything that diagnoses or says to "
         "stop medicine. Tests check all of this, and approval is still a person's click."),
        ("Are SMS or calls really sent?", "No. Approving only records the decision. Real SMS would need a DLT-registered "
         "sender in India."),
     ]),
    ("Forwarded cases and the 48-hour deadline", "Each case shows who forwarded it, the ASHA, and its step; overdue "
     "cases go to the top.", "Scenarios A, G.", [
        ("Why 48 hours?", "Our design choice, to cut the drop-off between referral and testing reported in Indian studies. "
         "It is not an official rule."),
        ("What if the person can't be reached?", "Each attempt is counted (\"Not Reached, 2 Tries\"); the case can be "
         "closed with a reason."),
     ]),
    ("Sputum at first contact", "For presumptive TB the ASHA collects sputum for a NAAT at the first visit.", "Scenario A.", [
        ("Why not wait for the X-ray?", "NTEP sends presumptive TB straight to NAAT. Waiting a week for the van delays "
         "diagnosis; an ICMR drone study cut sample-to-diagnosis time from about 15 days to 5, showing how much the "
         "transport step matters."),
        ("Which NAAT?", "Truenat (ICMR-validated, battery-operated, usable at peripheral labs) or CBNAAT at the TB Unit. "
         "Both also report rifampicin resistance."),
     ]),
    ("Mobile X-ray van", "The ASHA books a weekly van visit at a nearby site, with places left shown.", "Scenario A.", [
        ("Why a van?", "Rural areas lack X-ray machines. TB Mukt Bharat campaigns use mobile vans and handheld AI X-rays "
         "(3,000+ handheld units reported in the 2026 campaign)."),
        ("Is the schedule real?", "No, it is simulated (weekly visits at three Hanur-area sites)."),
        ("Why can the ASHA enter the van's own reading?", "Many vans already read X-rays with certified AI tools. Then "
         "she records Normal/Abnormal instead of uploading; our model is not needed."),
     ]),
    ("X-ray analysis", "Upload the X-ray to get an X-ray risk score.", "Scenarios A, B.", [
        ("Which model?", "v2: a DenseNet-121 pretrained on chest X-rays (torchxrayvision), fine-tuned end to end on "
         "JU-TB + TBX11K on a GPU, with Platt calibration. It runs as ONNX on a CPU and also returns a Grad-CAM heatmap."),
        ("How accurate?", "Same source (JU-TB test, 1,371 images): AUROC 0.99, 87.5% sensitivity, 99.0% specificity. "
         "Hospitals it never saw: Shenzhen AUROC 0.69 (n = 662; 91% sensitivity but only 22% specificity), Montgomery "
         "0.76 (n = 138). No outside set meets the WHO triage target (90% / 70%)."),
        ("Isn't 0.99 too good to be true?", "On the same source, yes. That is why we report the outside tests next to it, "
         "and show a Shenzhen false alarm in the demo (scenario K). A run with shuffled labels scored 0.48, so nothing "
         "leaks through the pipeline; the gap is a real generalisation problem."),
        ("What are the JU-TB shortcuts?", "Every tinted test image is TB, and image size follows the label. We checked: "
         "grey-only and single-size scores barely change, so the model does read the lungs. The demo uses grey "
         "640×640 images only."),
        ("Did you remove duplicates?", "Yes. 1,361 exact duplicates (some across train and test) were excluded."),
        ("What is the heatmap?", "Grad-CAM: where the model looked. It is returned once with the upload and never "
         "saved. When the model misses TB, more of the heatmap falls on the image border than on the lungs."),
     ]),
    ("Combined risk score", "One score from the cough and the X-ray, plus the next step.", "Scenarios A, B.", [
        ("How is it combined?", "Late fusion with likelihood ratios: chance before (a placeholder 10%) × how much the "
         "cough result shifts it × how much the X-ray shifts it. Each shift is capped: the weak cough model at ×0.5–2, the "
         "X-ray at ×0.2–10. The drawer shows the sums. It sets priority (High ≥ 30%, Medium ≥ 10%) only; the programme "
         "rules still set the next step."),
        ("Why not a trained fusion model?", "No public dataset has both a cough and an X-ray for the same person, so a "
         "fusion model can't be trained or validated. Likelihood ratios let each test be validated on its own data; the "
         "catch is that they assume the two tests are independent, which the note on screen says."),
        ("Can fusion stop someone being tested?", "No. A person with symptoms still goes to NAAT even when the fused "
         "chance is low; a test checks exactly that."),
     ]),
    ("NAAT result", "MTB Detected (RR Not Detected or RR Detected), MTB Not Detected, or Inconclusive.", "Scenarios A, C, G.", [
        ("What is RR?", "Rifampicin resistance. If detected, the person needs a drug-resistant regimen at the DR-TB centre."),
        ("Why does Inconclusive ask for a new sample?", "Truenat has a known rate of inconclusive results; the programme "
         "retests with a fresh sample."),
        ("What if NAAT is negative but symptoms continue?", "The case closes as MTB Not Detected; clinical diagnosis by "
         "the Medical Officer remains possible outside TBC²."),
     ]),
    ("Starting treatment", "The ASHA records that the Medical Officer started treatment: MO, PHC, weight band, "
     "Ni-kshay ID and notification.", "Scenarios A, C.", [
        ("Why doesn't the ASHA start treatment herself?", "Only the Medical Officer starts treatment; the ASHA supports it "
         "as treatment supporter."),
        ("Which regimen?", "Drug-sensitive TB: 2HRZE/4HRE, daily fixed-dose tablets by weight band (2 months intensive, "
         "4 months continuation)."),
        ("Why record Ni-kshay notification by hand?", "TB notification is mandatory, but TBC² never connects to Ni-kshay; "
         "the PHC notifies and the ASHA ticks it."),
     ]),
    ("Daily dose tracking", "Today's dose (Taken/Missed) and a 28-day strip; the missed-dose ladder.", "Scenario A, G.", [
        ("Why daily self-reports?", "It is the 99DOTS idea already used in India: cheap and daily."),
        ("Isn't self-reporting unreliable?", "Yes: in an Indian study 99DOTS had about 70% sensitivity and 61% "
         "specificity against urine tests. That's why we add IsoScreen spot checks."),
        ("Why a call at 3 missed days and a visit at 7?", "Our design choice: escalate gently before a long gap. "
         "Loss to follow-up is defined as an interruption of 30 days or more."),
     ]),
    ("IsoScreen urine test", "A urine strip that turns colour if isoniazid was taken in the last 1–2 days.",
     "Scenarios A, C, G.", [
        ("Why IsoScreen?", "It objectively checks the self-reports: \"INH Not Detected\" on a reported dose day raises "
         "the risk to high."),
        ("Why ask for hours since the dose?", "The strip is most reliable 6–48 hours after a dose; outside that the result "
         "may be wrong."),
        ("Why isn't it used for drug-resistant TB?", "Drug-resistant regimens usually have no isoniazid, so there is "
         "nothing to detect."),
        ("Is it part of NTEP?", "Not yet; it is used in research in India (e.g. trial NCT06526221). We frame it as a spot "
         "check. How often to test (every 14 or 30 days) is our design choice."),
     ]),
    ("Likely to stop treatment (dropout risk)", "Patients ranked by dropout risk with the top reasons.", "Scenario G.", [
        ("How is dropout risk calculated?", "An XGBoost model trained on 50,000 synthetic patients (outcome rates from the "
         "India TB Report 2024), walked in plain Python on the server; the reasons come from each tree split's "
         "contribution, like SHAP. An IsoScreen mismatch always means high risk."),
        ("How accurate is it?", "On synthetic patients: AUROC 0.68, and the top 20% of its list holds 41% of bad outcomes, "
         "versus 34% for ranking by missed doses alone. Logistic regression does as well (0.68, 40%), because the "
         "labels come from our own rule. So it only shows the pipeline works; real accuracy needs approved programme data."),
        ("Why show reasons?", "So the ASHA knows what to act on (visit, food support, side-effect review)."),
     ]),
    ("Karnataka blind-spot map", "Each district's TB notifications per person, compared with the state average.",
     "Scenario J.", [
        ("What does red mean?", "Fewer than 75% of the cases you'd expect if the district notified at the state's rate "
         "(136 per 100,000). That can mean missed TB (fewer tests, private doctors not notifying, distance) or simply "
         "less TB: it says where to look first."),
        ("Where is the data from?", "2018 notifications from the India TB Report 2019 (Annexure 1.13), Census 2011 "
         "population and Census district outlines. It is old because newer district figures aren't published in a "
         "form we could cite. The idea follows Pardeshi et al. (2021)."),
        ("Why isn't travel time on it?", "The travel-time map is a large raster; it was planned but left out for now."),
     ]),
    ("Nutrition support", "Shows whether the patient gets Ni-kshay Poshan Yojana.", "Patient drawer.", [
        ("What is it?", "Government nutrition support of Rs 1,000 a month for the whole treatment (doubled from Rs 500 in "
         "November 2024). Undernourished patients without it are flagged."),
     ]),
    ("Patient journey funnel", "Screened → Forwarded → Tested → On Treatment, with the share at each step.",
     "Top of both portals.", [
        ("Why show a funnel?", "It makes drop-offs visible, which is exactly where patients are lost."),
     ]),
    ("Login, roles and security", "Email and password login; pharmacist, ASHA and admin roles.", "Scenario I.", [
        ("Where is the data?", "Supabase (Postgres) in Mumbai, so it stays in India."),
        ("How is it protected?", "Row-level security is forced on every table; the browser key can't read any table; only "
         "the API's secret server key can, and it has no delete rights; the audit log is append-only; every request is "
         "checked for login and role."),
        ("Can an ASHA see the counter's data?", "No. The server refuses (403) and the page sends her back."),
        ("Why does the admin see both?", "A District TB Coordinator supervises both sides."),
        ("Is there an audit trail?", "Yes: who did what and when, for every change."),
        ("Is it DPDP-compliant?", "It follows its principles (consent per purpose, minimisation, India region, audit), but "
         "a formal compliance review would be needed before real use."),
     ]),
    ("Privacy and data", "Only synthetic records; uploads are never stored.", "Footer on every page.", [
        ("Do you use real patient data?", "No. Synthetic patients, simulated ABHA, ASHA names and van schedules. Models are "
         "trained on public research datasets (CC BY 4.0)."),
        ("What is stored about a screening?", "Answers and scores only, never the recording or the image."),
     ]),
    ("Design", "Two clean portals, teal theme, dark mode, works on phones.", "Scenario I.", [
        ("Why Chamarajanagar?", "A mostly rural district (about 83% rural, Census 2011) with forest-fringe and tribal "
         "villages around MM Hills and BR Hills, a hard setting for TB follow-up."),
        ("Does it work on a phone?", "Yes: the layout adapts down to 360 px and fields are 16 px so iPhones don't zoom."),
        ("Why dark mode?", "Readability in low light and on cheap screens; it follows the device setting."),
     ]),
    ("Technology and deployment", "Next.js website on Vercel; FastAPI API on Render; Supabase; ONNX models.",
     "Live site.", [
        ("Why these tools?", "FastAPI and ONNX run the models on a CPU cheaply; Next.js gives a fast, phone-friendly site; "
         "Supabase gives Postgres, login and row-level security in Mumbai."),
        ("Why does the first request take time?", "The free API plan sleeps when idle (about a minute to wake, ~30 s for the "
         "first cough score). Paid hosting removes this."),
        ("Why do API calls go through the website's own address?", "Ad blockers block requests to other domains; routing "
         "/api through the site avoids that."),
        ("Can it run without internet?", "Not yet. An offline-first version (queued actions) is planned for ASHAs."),
     ]),
]

TOUGH = [
    ("How is this different from Cough Against TB or qXR?", "Those are single checks (cough, or X-ray). TBC² is the "
     "workflow around them: counter screening, ASHA follow-up through testing and treatment, and dropout tracking. "
     "Certified tools like the van's AI X-ray can plug in (the van-reading option)."),
    ("What if the AI is wrong?", "It can only add checks. Symptoms always go to NAAT, a clear X-ray settles a cough false "
     "alarm, and only a NAAT confirms TB. Scenarios B and D show both kinds of error."),
    ("Who is responsible if a case is missed?", "Decisions stay with people: the practitioner forwards, the ASHA acts, the "
     "Medical Officer treats. TBC² is decision support, and today a prototype not for clinical use."),
    ("Is this a medical device?", "As software used for screening decisions it would likely need regulatory review "
     "(CDSCO) and clinical validation before real use."),
    ("Why would a pharmacist bother?", "NTEP pays an informant incentive (Rs 500) when a referred person is diagnosed; "
     "TBC² could show referral outcomes and support claiming it. Today we show the outcomes in the funnel."),
    ("Will ASHAs accept another app?", "Studies report ASHA digital burden (device problems, data costs, tracking-app "
     "protests). So: no location tracking, few taps, and later offline mode and Kannada."),
    ("What does it cost to run?", "The prototype runs on free tiers; models run on CPU, no GPU needed for scoring."),
    ("How would you validate it?", "Prospective study with NAAT as the reference: cough + X-ray on the same people, "
     "measuring sensitivity/specificity and time from counter to treatment."),
    ("What did you learn that changed the design?", "The X-ray outside test (0.69–0.76 against 0.99 in-source) and the "
     "cough shortcut (0.99) showed headline numbers can mislead; we report honest numbers and keep the rules in charge. "
     "On CODA, the cough sound added little beyond weight, pulse and symptoms (0.79 vs 0.78)."),
    ("What's next?", "Put the CODA counter model (S2) into the app; train the X-ray on more hospitals; Kannada wording "
     "checked by a speaker; offline mode for ASHAs; a validation plan with the programme."),
]

NUMBERS = [
    ["X-ray v2, JU-TB test (n = 1,371)", "AUROC 0.99 · 87.5% sens · 99.0% spec"],
    ["X-ray v2, outside tests", "Shenzhen AUROC 0.69 (n = 662, spec 22%) · Montgomery 0.76 (n = 138)"],
    ["X-ray, shuffled-label check", "AUROC 0.48 (nothing leaks)"],
    ["Counter S2 on CODA (not yet in app)", "AUROC 0.79 · without cough 0.78"],
    ["Cough, clinic-only (TBscreen) CV", "AUROC 0.67 (CI 0.56–0.77, n = 122 people)"],
    ["Cough, home-vs-clinic shortcut check", "AUROC 0.99 (why mixed numbers are inflated)"],
    ["WHO triage target", "≥ 90% sensitivity, ≥ 70% specificity"],
    ["Dropout model (synthetic only)", "AUROC 0.68 · 41% of bad outcomes in top 20% (rule: 34%)"],
    ["Blind spots, Karnataka 2018", "State 136/100k · Chamarajanagar 70% of expected"],
    ["99DOTS vs urine test (India)", "≈70% sensitivity, 61% specificity"],
    ["Pre-treatment loss (Chennai)", "22%"],
    ["Ni-kshay Poshan Yojana", "Rs 1,000 / month during treatment"],
    ["NTEP informant incentive", "Rs 500 when a referral is diagnosed"],
    ["TB helpline (Ni-kshay Sampark)", "1800-11-6666"],
]

TROUBLE = [
    ["\"Waking Up…\" for a while", "Normal for ~1 minute after idle. Open /api/status in a tab."],
    ["Stuck on \"Checking Your Login…\"", "API asleep: wait a minute, reload."],
    ["Sign-in fails with an ad blocker", "Allow the site in the blocker (sign-in goes to supabase.co)."],
    ["Old colours or layout", "Ctrl+Shift+R."],
    ["No internet at the venue", "Run locally without Supabase (see demo-kit/README.md, section 7)."],
]

SOURCES = (
    "NTEP / Central TB Division publications (tbcindia.mohfw.gov.in); TB Mukt Bharat Abhiyan Campaign 2026; PIB releases "
    "on the 100-day campaign and Ni-kshay Poshan Yojana (Oct 2024); WHO target product profile for TB triage; CODA TB "
    "DREAM Challenge (medRxiv 2024); Swaasa (Sci Rep 2023); Wadhwani AI Cough Against TB; Thomas et al. 2020 (99DOTS vs "
    "urine isoniazid); Chennai pre-treatment loss cohort; rural Bihar pre-diagnostic loss study; ICMR drone sample "
    "transport study (Telangana); Truenat ICMR/NIRT reviews; ABHA uptake studies (Bhopal/Raisen, Agra); DPDP Rules 2025; "
    "IsoScreen India trial NCT06526221. Datasets: JU-TB (Ghosh and Singh, Mendeley, CC BY 4.0); TBscreen/Coswara via the "
    "Kaggle TB cough set; Shenzhen and Montgomery (NLM, Jaeger et al. 2014); TBX11K; CODA TB. Map: India TB Report 2019 "
    "Annexure 1.13 via hssling/india-tb-priority-tool (CC BY 4.0), Census 2011, guneetnarula/indian-district-boundaries "
    "(MIT); Pardeshi et al. 2021. Full links: docs/ and data/README.md."
)


# ---------------------------------------------------------------- layout


def table(rows, widths, header=None):
    data = ([[Paragraph(h, S["cellb"]) for h in header]] if header else []) + [
        [Paragraph(str(c), S["cellb" if i == 0 else "cell"]) for i, c in enumerate(r)] for r in rows
    ]
    t = Table(data, colWidths=widths, hAlign="LEFT")
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#e4e7e5")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), MINT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, TEAL)]
    t.setStyle(TableStyle(style))
    return t


def on_page(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(TEAL)
    canvas.rect(0, h - 5, w, 5, stroke=0, fill=1)
    if doc.page > 1:
        canvas.setFont("Sans", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, "TBC² Demo Guide · Phase III evaluation · The MedMinds")
        canvas.drawRightString(w - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build():
    doc = SimpleDocTemplate(
        str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
        title="TBC² Demo Guide", author="The MedMinds", subject="Demo script and evaluator questions",
    )
    W = A4[0] - 36 * mm
    story = [Spacer(1, 30 * mm)]
    logo = Logo(42 * mm)
    logo.hAlign = "CENTER"
    story += [logo, Spacer(1, 10 * mm), p("TBC² Demo Guide", "title"), Spacer(1, 3 * mm),
              p("TB Care Coordinator · Phase III evaluation, 11 December 2026", "subtitle"),
              p("The MedMinds", "subtitle"), Spacer(1, 14 * mm),
              p("How to show every feature, and the questions evaluators are likely to ask, with answers. "
                "All patients, ABHA records, ASHA names and van schedules are simulated; the cough and X-ray scores come "
                "from the real models. Prototype for demonstration only, not for clinical use.", "subtitle"),
              Spacer(1, 10 * mm), p(f"<b>{SITE}</b>", "subtitle"), PageBreak()]

    story += [p("1. At a glance", "h1"), table(QUICK, [45 * mm, W - 45 * mm]), Spacer(1, 4 * mm),
              p("ABHA demo numbers (tick consent first)", "h2"),
              table(ABHA, [38 * mm, 70 * mm, W - 108 * mm], ["ABHA number", "Fills in", "Use it to show"]),
              p("Test files (checked through the real API, no symptoms ticked)", "h2"),
              table(FILES, [62 * mm, 15 * mm, 30 * mm, W - 107 * mm], ["File", "Truth", "Score", "Result"]),
              Spacer(1, 3 * mm),
              p("Before presenting: open the site and wait for <b>● Back End: Running</b>; run one screening to warm "
                "up the API (first one ~30 s, then 2–3 s); use a second Incognito window for the other role; stop "
                "any local servers.", "small"), PageBreak()]

    story += [p("2. The 2-minute pitch", "h1"),
              p("India carries about a quarter of the world's TB. People are lost at every step: they cough for weeks "
                "before reaching a test, many referred people are never tested, and some stop the 6-month treatment. "
                "TBC² connects the first place people go, the chemist's counter, to the community health worker who can "
                "see them through testing and treatment."),
              p("<b>Counter:</b> a 2-minute check with ABHA history, symptoms and a cough recording gives a risk score and "
                "the programme's recommended action; the practitioner forwards with consent. <b>ASHA:</b> contact within "
                "48 hours, sputum for NAAT, the mobile X-ray van, a combined risk score, the NAAT result and the start of "
                "treatment, then daily doses, IsoScreen spot checks and a dropout-risk list with suggested next steps "
                "that she approves."),
              p("<b>Principles:</b> programme rules stay in charge (AI can add a check, never cancel one); a person "
                "approves every action; no real patient data; honest accuracy numbers."),
              Spacer(1, 4 * mm), p("3. Demo scenarios", "h1")]
    for title, text in SCENARIOS:
        story.append(KeepTogether([p(title, "h2"), p(text)]))

    story += [Spacer(1, 6 * mm), CondPageBreak(70 * mm), p("4. Every feature, with the questions to expect", "h1"),
              p("For each feature: what it does, where to show it, then likely \"why\" questions with short answers.",
                "small")]
    for name, what, show, qa in FEATURES:
        block = [CondPageBreak(45 * mm), p(name, "h2"), p(what), p(f"<b>Show it:</b> {show}", "small")]
        for q, a in qa:
            block.append(KeepTogether([p("Q. " + q, "q"), p(a, "a")]))
        story += block

    story += [Spacer(1, 6 * mm), CondPageBreak(70 * mm), p("5. Tough questions", "h1")]
    for q, a in TOUGH:
        story.append(KeepTogether([p("Q. " + q, "q"), p(a, "a")]))

    story += [Spacer(1, 4 * mm), CondPageBreak(90 * mm), p("6. Numbers to quote", "h1"),
              table(NUMBERS, [70 * mm, W - 70 * mm]),
              Spacer(1, 4 * mm), CondPageBreak(50 * mm), p("7. If something goes wrong", "h1"),
              table(TROUBLE, [62 * mm, W - 62 * mm]),
              Spacer(1, 6 * mm), p("Sources", "h2"), p(SOURCES, "small")]

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
