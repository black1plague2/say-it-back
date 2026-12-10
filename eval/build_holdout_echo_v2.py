"""Writes eval/holdout_echo_v2.jsonl (frozen before echo detection v2 was designed). AI-written, AI-labelled.

30 reworded echoes (the helper's sentence restated with different wording or order, nothing of the patient's own)
plus 30 genuine own-words correct answers, 5 of each per plan. Labeller is Claude (an AI), not a clinician.
Run once; the output file is committed and then never edited.
"""
import json
import pathlib

E = "reworded_echo"
G = "genuine"
ROWS = [
 # blood-thinner
 ("blood-thinner", "p1", E, "If a dose gets missed, you should take it the moment you recall, provided it is still the same day, and you must not double up on doses to compensate."),
 ("blood-thinner", "p2", E, "Apixaban should not be discontinued unless the doctor instructs it, and it needs to be continued for a minimum of three months."),
 ("blood-thinner", "p3", E, "Aspirin, ibuprofen and naproxen are to be avoided unless the doctor confirms they are safe, because they make bleeding more likely."),
 ("blood-thinner", "p4", E, "You need to phone 911 or head to the emergency room immediately if you get severe bleeding, vomit like coffee grounds, bloody stool, a sudden terrible headache, a blow to the head, chest pain or trouble breathing."),
 ("blood-thinner", "p5", E, "The follow-up at the blood clinic is with Nurse Okafor on the 14th of March at 10 in the morning."),
 ("blood-thinner", "p1", G, "I'd take it when I remember, same day only. I wouldn't ever take double the next time."),
 ("blood-thinner", "p2", G, "I keep going with the apixaban even if I feel fine. Only the doctor can say stop, and it's three months at the very least."),
 ("blood-thinner", "p3", G, "No painkillers like Advil or aspirin for me unless I check with the doctor first. They can make me bleed."),
 ("blood-thinner", "p4", G, "If I'm bleeding badly, throw up something that looks like coffee grounds, hit my head or have chest pain, I call 911 or go to the ER straight away."),
 ("blood-thinner", "p5", G, "I'm seeing Nurse Okafor at the blood clinic, March 14, ten o'clock. Putting it in my phone now."),
 # child-antibiotic
 ("child-antibiotic", "p1", E, "The amoxicillin dose is 7.5 ml orally two times daily, once in the morning and once in the evening, roughly 12 hours between."),
 ("child-antibiotic", "p2", E, "Continue the medication for the whole 10 days, including if the child seems better after two or three days."),
 ("child-antibiotic", "p3", E, "If the child has difficulty breathing, a swollen face or lips, or a hive rash after a dose, call 911 right now."),
 ("child-antibiotic", "p4", E, "The clinic should be called when the child's temperature stays higher than 102 F two days into the antibiotic."),
 ("child-antibiotic", "p5", E, "The ear check is on January 21 at 9 am, and to change that time you can call 555-0177."),
 ("child-antibiotic", "p1", G, "Morning and night, so about twelve hours between, 7.5 ml each time."),
 ("child-antibiotic", "p2", G, "Even if she's running around happy by day 3, I still finish all ten days so the infection really goes away."),
 ("child-antibiotic", "p3", G, "If after a dose her lips puff up, she can't breathe properly or gets hives, that's an emergency and I'd dial 911."),
 ("child-antibiotic", "p4", G, "If his temperature is still over 102 after two days on the medicine I ring the clinic."),
 ("child-antibiotic", "p5", G, "Ear appointment 21 Jan at nine. If it doesn't suit, I phone 555-0177 to move it."),
 # heart-failure
 ("heart-failure", "p1", E, "One furosemide 40 mg tablet is taken each morning, because in the morning it stops you waking in the night for the bathroom."),
 ("heart-failure", "p2", E, "If your weight goes up 3 pounds within a day or 5 pounds within a week, the clinic at 555-0121 must be called."),
 ("heart-failure", "p3", E, "Severe difficulty breathing, or being unable to lie flat because of it, means calling 911 immediately."),
 ("heart-failure", "p4", E, "When swelling in the feet or ankles is getting worse, the clinic should be contacted."),
 ("heart-failure", "p5", E, "Your visit to the heart clinic is January 9 at 1 pm, and the weight log should come with you."),
 ("heart-failure", "p1", G, "My water pill, furosemide, goes first thing every morning, one tablet. That way I'm not up half the night."),
 ("heart-failure", "p2", G, "I weigh myself daily. Up three pounds overnight or five over the week and I phone 555-0121."),
 ("heart-failure", "p3", G, "If I'm gasping for air or I can't lie flat because of it, I call 911, I don't wait."),
 ("heart-failure", "p4", G, "My ankles and feet puffing up more than before, that's a reason to call the clinic."),
 ("heart-failure", "p5", G, "Heart clinic on the ninth of January at one in the afternoon, and I take my weight diary along."),
 # metformin-start
 ("metformin-start", "p1", E, "When a dose is forgotten, leave it out and take the following one at the normal time, never taking a double amount."),
 ("metformin-start", "p2", E, "Metformin ought to be taken with food every time, as that helps stop the stomach getting upset."),
 ("metformin-start", "p3", E, "Call 911 straight away for rapid breathing together with unusual drowsiness, bad stomach pain with weakness, or fainting."),
 ("metformin-start", "p4", E, "The doctor needs to be told ahead of any dye scan or surgery, since metformin might have to be paused."),
 ("metformin-start", "p5", E, "There is a blood test and visit on February 18 at 8:30 am, and nothing should be eaten before the blood test."),
 ("metformin-start", "p1", G, "If I forget, I just skip that one and carry on at the next normal time. Never two at once."),
 ("metformin-start", "p2", G, "With my meals, otherwise my tummy gets upset."),
 ("metformin-start", "p3", G, "Breathing fast and feeling really drowsy, or awful belly pain and weak, or if I faint, I get 911."),
 ("metformin-start", "p4", G, "Before a scan with contrast dye or an operation I tell the doctor, because I might need to stop the metformin for a bit."),
 ("metformin-start", "p5", G, "Feb 18, 8:30 in the morning, for bloods. I have to come fasting."),
 # new-inhaler
 ("new-inhaler", "p1", E, "The brown fluticasone inhaler is used at 2 puffs each morning and 2 puffs each night, including when you are feeling well."),
 ("new-inhaler", "p2", E, "The blue albuterol inhaler is for 2 puffs only if you wheeze, cough or get short of breath."),
 ("new-inhaler", "p3", E, "If the blue inhaler fails to ease your breathing in 15 minutes, you should call 911 right away."),
 ("new-inhaler", "p4", E, "When you are too breathless to say a complete sentence, call 911 immediately."),
 ("new-inhaler", "p5", E, "The breathing test and visit takes place on April 6 at 2 pm."),
 ("new-inhaler", "p1", G, "Brown one is my everyday one. Two puffs morning, two at night, and I don't skip it just because I feel good."),
 ("new-inhaler", "p2", G, "The blue one is only for when things flare up, wheezing or coughing or short of breath, two puffs."),
 ("new-inhaler", "p3", G, "If I've used the blue one and a quarter of an hour later I'm still struggling, I call 911."),
 ("new-inhaler", "p4", G, "When I can't get a whole sentence out without gasping, that's a 911 call."),
 ("new-inhaler", "p5", G, "Lung test, April 6th, two in the afternoon."),
 # wound-care
 ("wound-care", "p1", E, "Two 500 mg acetaminophen tablets may be taken every 6 hours when needed for pain, with no more than 8 tablets across 24 hours."),
 ("wound-care", "p2", E, "A painful swollen calf, chest pain or difficulty breathing mean calling 911 straight away."),
 ("wound-care", "p3", E, "The surgeon should be called if a fever reaches 101 F or above."),
 ("wound-care", "p4", E, "For 4 weeks, nothing heavier than 10 pounds should be lifted."),
 ("wound-care", "p5", E, "The wound check with Dr. Lindqvist is booked for February 2 at 11 am."),
 ("wound-care", "p1", G, "Paracetamol, two of the 500s, every six hours if it hurts. Never more than eight in a day."),
 ("wound-care", "p2", G, "Chest pain, trouble breathing, or my calf swelling up and hurting, I call 911 right then."),
 ("wound-care", "p3", G, "If my temperature hits 101 or higher, I call the surgeon."),
 ("wound-care", "p4", G, "A month of no heavy lifting, nothing over ten pounds, so no big grocery bags."),
 ("wound-care", "p5", G, "See Dr. Lindqvist about the wound on 2 Feb at 11."),
]

if __name__ == "__main__":
    out = pathlib.Path(__file__).parent / "holdout_echo_v2.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for i, (plan, pt, kind, reply) in enumerate(ROWS):
            echo = kind == E
            f.write(json.dumps({
                "id": f"ho-{i:03d}", "lang": "en", "plan": plan, "point": pt, "kind": kind,
                "label": "parrot" if echo else "correct", "should_pass": not echo,
                "made_by": "AI-written (Claude) and AI-labelled; not a clinician",
                "reply": reply}, ensure_ascii=False) + "\n")
