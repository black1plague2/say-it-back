"""Six built-in synthetic care plans. All names and details are fictional."""
from __future__ import annotations

HEADER = "SYNTHETIC - NOT REAL PATIENT DATA"

_PLANS = [
    {
        "id": "blood-thinner",
        "title": "Blood thinner after a clot",
        "patient": "Maria Delgado (fictional)",
        "text": f"""{HEADER}
Discharge instructions: Maria Delgado, age 58
Reason for stay: blood clot in the left leg (deep vein thrombosis)

Your new medicine: apixaban (a blood thinner)
Take apixaban 5 mg by mouth twice a day, about 12 hours apart (8 am and 8 pm).
Take it with or without food.
If you miss a dose, take it as soon as you remember on the same day. Do not take two doses at once to make up for it.
Do not stop apixaban unless your doctor tells you to. Keep taking it for at least 3 months.
Do not take aspirin, ibuprofen or naproxen unless your doctor says it is safe. They raise your risk of bleeding.
Tell every doctor and dentist that you take a blood thinner.
Use a soft toothbrush and an electric razor.

Call 911 or go to the emergency room right away if you have:
- Bleeding that does not stop after 10 minutes of pressure
- Vomit that looks like coffee grounds, or black or bloody stools
- A sudden bad headache, or a fall where you hit your head
- Sudden chest pain or trouble breathing

Follow-up:
Blood clinic visit on 14 March at 10 am with Nurse Okafor.
Bring all your medicine bottles to the visit.
Call the clinic at 555-0142 if you have questions.
""",
    },
    {
        "id": "new-inhaler",
        "title": "New inhaler for asthma",
        "patient": "Jamal Whitfield (fictional)",
        "text": f"""{HEADER}
Clinic instructions: Jamal Whitfield, age 34
Reason for visit: asthma that is not well controlled

You have two inhalers. They do different jobs.
Your DAILY inhaler (preventer) is the brown one: fluticasone. Use 2 puffs every morning and 2 puffs every night, even when you feel well.
Rinse your mouth with water and spit after each use of the brown inhaler.
Your RESCUE inhaler (reliever) is the blue one: albuterol. Use 2 puffs only when you are wheezing, coughing or short of breath.
The blue inhaler works in minutes but does not treat the swelling in your lungs. It does not replace the brown inhaler.
Shake each inhaler well before you use it. Wait 1 minute between puffs.
Keep the blue inhaler with you at all times.
If you need the blue inhaler more than 2 days a week, call the clinic. Your asthma may need a change in treatment.

Call 911 right away if:
- Your lips or fingernails look blue or gray
- The blue inhaler does not help your breathing within 15 minutes
- You are too short of breath to speak a full sentence

Follow-up:
Breathing test and visit on 6 April at 2 pm.
Bring both inhalers to the visit.
""",
    },
    {
        "id": "child-antibiotic",
        "title": "Antibiotic liquid for a child",
        "patient": "Parent of Aiden Brooks, age 5 (fictional)",
        "text": f"""{HEADER}
Instructions for parents: Aiden Brooks, age 5, weight 18 kg
Reason for visit: ear infection

Your child's new medicine: amoxicillin liquid, 400 mg in 5 ml.
Give 7.5 ml by mouth 2 times a day, in the morning and in the evening, about 12 hours apart.
Give it for 10 days, even if your child feels better after 2 or 3 days.
Use the dosing syringe from the pharmacy. Do not use a kitchen spoon.
Shake the bottle well before each dose. Keep the bottle in the refrigerator.
Throw away any leftover medicine after the 10 days are finished.
If your child vomits within 15 minutes of a dose, give the dose again once. If it happens again, call the clinic.
If you miss a dose, give it when you remember. Do not give two doses close together.
Acetaminophen can be used for pain or fever as directed on the package.

Call the clinic if:
- Fever is still above 102 F after 2 days of the antibiotic
- Your child has watery diarrhea 4 or more times in one day

Call 911 right away if your child has trouble breathing, swelling of the face or lips, or a rash with hives after a dose.

Follow-up:
Ear check on 21 January at 9 am. Call 555-0177 to change the time.
""",
    },
    {
        "id": "wound-care",
        "title": "Wound care after surgery",
        "patient": "Priya Nair (fictional)",
        "text": f"""{HEADER}
Discharge instructions: Priya Nair, age 46
Procedure: gallbladder removal through small cuts (laparoscopic)

Caring for your cuts:
Keep the bandages dry for 2 days. After that you may shower and let soapy water run over the cuts.
Pat the cuts dry. Do not rub. Do not soak in a bath, pool or hot tub for 2 weeks.
Do not put creams, powders or ointments on the cuts.
Skin glue or paper strips may be on your cuts. Let them fall off by themselves.
Do not lift anything heavier than 10 pounds (a full gallon of milk is about 8 pounds) for 4 weeks.
Walk a little every day. It helps prevent clots and helps healing.

Pain medicine:
Take acetaminophen 500 mg, 2 tablets every 6 hours as needed for pain. Do not take more than 8 tablets in 24 hours.

Call the surgeon at 555-0108 if you have:
- Redness that spreads around a cut, or pus or a bad smell from a cut
- Fever of 101 F or higher
- A cut that opens up
- Vomiting that does not stop

Call 911 right away for chest pain, trouble breathing or a swollen, painful calf.

Follow-up:
Wound check with Dr. Lindqvist on 2 February at 11 am.
""",
    },
    {
        "id": "metformin-start",
        "title": "Starting metformin for type 2 diabetes",
        "patient": "Robert Haines (fictional)",
        "text": f"""{HEADER}
Clinic instructions: Robert Haines, age 61
Reason for visit: new diagnosis of type 2 diabetes

Your new medicine: metformin 500 mg tablets.
Take 1 tablet with your evening meal for the first 7 days. Then take 1 tablet with breakfast and 1 tablet with your evening meal.
Always take metformin with food. This helps prevent an upset stomach.
Mild nausea or loose stools are common in the first weeks and usually get better.
If you miss a dose, skip it and take the next dose at your usual time. Do not double up.
Check your blood sugar every morning before you eat and write it down. Bring the log to your visit.
Your goal for the morning check is between 80 and 130.
Drink water through the day. Limit sugary drinks and juice.
Tell your doctor before any scan that uses dye, or if you are going to have surgery. You may need to pause metformin.

Call the clinic at 555-0163 if:
- Your blood sugar is above 300 two mornings in a row
- Vomiting or diarrhea lasts more than 1 day and you cannot keep fluids down

Call 911 right away if you have fast breathing with unusual sleepiness, severe stomach pain with weakness, or you pass out.

Follow-up:
Blood test and visit on 18 February at 8:30 am. Do not eat before the blood test.
""",
    },
    {
        "id": "heart-failure",
        "title": "Heart failure discharge",
        "patient": "Eleanor Voss (fictional)",
        "text": f"""{HEADER}
Discharge instructions: Eleanor Voss, age 72
Reason for stay: heart failure (fluid building up in the body)

Your medicines:
Furosemide 40 mg (a water pill): take 1 tablet every morning. Taking it in the morning keeps you from getting up at night.
Take your other medicines as listed on your medicine sheet.
Weigh yourself every morning after you use the toilet and before you eat, in the same clothes. Write the number down.
Your dry weight (usual weight) is 154 pounds.
Call the clinic at 555-0121 if you gain 3 pounds in 1 day or 5 pounds in 1 week.
Eat less than 2,000 mg of salt a day. Do not add salt at the table. Check food labels for sodium.
Drink no more than 6 cups (1.5 litres) of fluid a day.
Raise your head with 2 pillows if it is hard to breathe lying flat, and tell the clinic.
Swelling in your feet or ankles that is getting worse also means you should call the clinic.

Call 911 right away if you have:
- Chest pain that does not go away
- Severe trouble breathing, or you cannot lie down because of it
- Fainting
- Coughing up pink, frothy spit

Follow-up:
Heart clinic visit on 9 January at 1 pm. Bring your weight log.
""",
    },
]


def list_plans() -> list[dict]:
    return [{"id": p["id"], "title": p["title"], "patient": p["patient"]} for p in _PLANS]


def get_plan(plan_id: str) -> dict | None:
    for p in _PLANS:
        if p["id"] == plan_id:
            return dict(p)
    return None


def plan_ids() -> list[str]:
    return [p["id"] for p in _PLANS]
