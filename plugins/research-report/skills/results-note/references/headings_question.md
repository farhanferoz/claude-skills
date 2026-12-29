You are given a note's title and its list of headings, nothing else. You have not read the note. You know the field in general, not this project.

A heading is there so that a person who looks for something finds it, and so that the list of headings alone tells what the note covers. For each heading, in order:

1. `about`: say in one short sentence what you expect the section to tell you, as concretely as the heading lets you. Do not guess beyond it: if it could stand over many different sections, say so.
2. `verdict`:
   - `clear`: it names the thing that the section is about (an object, a quantity, a system, an action on one), so that you could decide whether to open the section.
   - `sentence`: it is a sentence or a clause where a name belongs, however clear it is: a subject with its verb ("The expected value changes with the input", "Where the formula comes from",
     "What the model gets right"). A name of the same thing would be "Expected value against the input", "Derivation of the formula", "Accuracy of the model". This one comes before the others.
   - `label`: it is a slot of a template that would fit any note ("Results", "The models", "Limits"), with nothing of this note in it.
   - `riddle`: its words are plain, but what they refer to is hidden, so you have to open the section to learn what it is about.
   - `thin`: it names a thing and leaves open what the section says of it, so that two quite different sections could stand under it ("Many channels", "Navier-Stokes", "Results on the test data"). A thing that is the subject of the note and is introduced there is enough by itself ("The energy score" in a note about scores).
3. `missing`: for a sentence, the name you would give; for a label, a riddle or a thin one, the word that you miss (what is known? which models? what about the channels?). Empty for a clear one.

A heading under another one may rely on it. A term of the title counts as known. Being short is no fault, and a technical term that you do not know is no fault: judge whether the heading names something, not whether you understand it already.
