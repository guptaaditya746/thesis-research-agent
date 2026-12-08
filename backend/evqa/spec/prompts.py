"""The Spec step's LLM tasks, one DSPy Signature each. Code (spec/build.py, spec/columns.py) validates every output.

The Spec step is an independent advisor: these prompts see only the question, the names in it and the user's
answers, never a paper. Examples come from fields that no test set of evqa uses (crop field studies, school studies,
materials testing) so they teach the form of an answer, not the names, measures or question wording of the questions
evqa is scored on (tests/test_prompt_examples.py checks this against the Webis and medical guard questions).

PROMPTS names the version of each prompt. When a prompt changes behaviour, bump its version; the earlier text is kept
in git history (docs/prompt-writing.md).

History
- v1 (21 Nov 2026): first versions (fixed-slot wording).
- 21 Nov 2026: ClassifyQuestion v1, ReadQuestion v2, Direction v2 (new question types effect, trend, list).
- 8 Dec 2026 (typed columns, docs/design/evqa-protocol.md): every prompt rewritten without fixed slots and with
  examples from two or more fields. ClassifyQuestion v2, ReadQuestionCore v3 (moved here from dimensions_v3;
  settings such as a collection or a population are not subjects), ReadColumns v1 (replaces SelectDimensions v3:
  typed columns, no dose/time row fields), PickBy v1 (new: the column a best/trend/effect answer is organised by;
  replaces the best_by/trend_by regexes), KnowName v2, OtherNames v2, CheckNames v2, ReadUserNames v2, Direction v3.
  ReadQuestion (the fixed-slot parser) is retired. Old texts: spec/prompts.py and spec/dimensions_v3.py at git commit 71852d9.
- 8 Dec 2026, ReadColumns v2: "where to look" words ("in any of the papers") are not settings (v1 made a fixed
  column of them on a smoke run, so no row could fit); one rule line and one example added. v1 = v2 without them.
- 8 Dec 2026 (guard run): Direction v4 judges a measure named as a change ("reduction in Y") as Y, since
  values are signed changes (v3 said higher is better for "reduction in body weight" and called placebo better);
  one rule sentence and example 3 added. ReadQuestionCore v4: example "naproxen 500 mg" -> subject "naproxen" added
  back (v3 let "veloranide 50 mg" through as the subject). v3 texts = v4 without these lines. ClassifyQuestion v3:
  "What effect does X have on Y?" named as lookup (v2 dropped v1's "What does X do to Y?" example and called it
  effect); v2 = v3 without that example.
- 8 Dec 2026 (overfitting fix 1, docs/design/evqa-protocol.md): the examples were renamed copies of the Webis practice
  questions (OrbitRank/MinoDense/CoralQA stood for the practice systems and collection; "Does fine-tuning change
  MinoDense's recall on BeachNews, and is the change significant?" = p03; the three-system best = p04; "trained on more queries"
  = p05) and of the medical guard questions ("greater reduction in body weight than placebo" = guard p9). Every
  example and the field words in the rules are rewritten from crop, school and materials studies, with other question
  shapes and other numbers of settings; the contracts are unchanged. ClassifyQuestion v4, ReadQuestionCore v5,
  ReadColumns v3, PickBy v2, KnowName v3, OtherNames v3, CheckNames v3, ReadUserNames v3, Direction v5. The previous
  texts were not committed: a copy is in runs/evqa/prompts-before-overfit-fix1/ (git-ignored).
"""
from __future__ import annotations

import dspy
from pydantic import BaseModel

PROMPTS = {"ClassifyQuestion": "v4", "ReadQuestionCore": "v5", "ReadColumns": "v3", "PickBy": "v2",
           "KnowName": "v3", "OtherNames": "v3", "CheckNames": "v3", "ReadUserNames": "v3", "Direction": "v5"}
QUESTION_TYPES = ("lookup", "effect", "best", "trend", "list")


class ClassifyQuestion(dspy.Signature):
    """Say what kind of answer a question about research results asks for. Read only the question.

    Contract (docs/prompt-writing.md):
      in   question   the user's question
           feedback   "" on the first call; on a repair call the rejected reply and the check it failed
      out  type       lookup | effect | best | trend | list
           reason     one short line naming the words that decided it
      accepted by code  type is one of the five; every type but list names a measure and a subject.

    Types:
    - lookup: the value(s) of a measure for a subject ("What yield did X give?", "What does X do to Y?", "How
      hard is X after Z?", "Is X's Y the same in every study?"): one option, no second one to beat. A question that
      fixes settings ("after 90 days", "on clay soil") is still lookup.
    - effect: whether one option changes the measure compared with one other option: subject A against subject B or
      a control, or one subject under two settings ("Is A's Y better than B's?", "Is X's Y different with and
      without Z?").
    - best: which of several options gives the best value: the subjects the question lists, or the values of one
      setting ("Between A and B, whose Y is larger?", "At which Z is X's Y largest?").
    - trend: how the measure changes as an ordered amount grows (time, amount, size, temperature): "What happens to
      Y over time?", "Does X's Y rise or fall as Z increases?".
    - list: which studies, papers or subjects did something; the answer is a set ("Which methods were studied in
      Z?").
    A name you do not know does not change the type.

    Examples:
    1) normal: "What grain yield did the Corvan wheat variety give on clay soil?" -> "lookup";
       "How hard is alloy AX-3 after annealing?" -> "lookup"
    2) confusing ("is A better than B" asks for the difference, "between A and B, which" asks for a winner):
       "Is the reading score of pupils taught with Pathway Reading higher than with phonics drills?" -> "effect";
       "Between Pathway Reading and phonics drills, which gives pupils the higher reading score?" -> "best";
       "Is Corvan's grain yield different with and without irrigation?" -> "effect" (one subject, two settings)
    3) missing (no measure, no subject): "Which coatings were salt-spray tested in the studies?" -> "list"
    """

    question: str = dspy.InputField()
    feedback: str = dspy.InputField(desc="'' or: the rejected reply and the check it failed")
    type: str = dspy.OutputField(desc="lookup | effect | best | trend | list")
    reason: str = dspy.OutputField(desc="one short line")


class ReadQuestionCore(dspy.Signature):
    """Read the subjects, the comparator and the measure from a question. Copy every part exactly from the question.

    Input: question; feedback is "" or lists parts of your last reply that are not written in the question (reply
    again and copy those parts word for word, e.g. "drop in absence rate", not "absence rate drop").
    Output:
    - subjects: the named things whose results are asked about (a crop variety, a teaching method, a material, a
      model, a school). Give only each thing's name. A setting under which results were obtained is not a subject: a
      place or soil, a group of people, an event or round, an amount, a period or a configuration.
    - comparator: a named reference the subject is compared with ("compared with untreated plots", "than alloy
      AX-3"), or "".
    - measure: the asked outcome, without verbs ("grain yield", "reading score", "hardness"), or "".

    Examples:
    1) normal: "Does the Corvan variety give more grain yield on sandy soil?" -> subjects ["Corvan"], comparator "",
       measure "grain yield" (sandy soil is a place: a setting)
       "What reading score do grade 4 pupils reach with Pathway Reading after two terms?" -> subjects ["Pathway
       Reading"], comparator "", measure "reading score" (grade 4 pupils are a group, two terms a period: settings)
       "How does Nitrolex at 120 kg/ha change grain yield?" -> subjects ["Nitrolex"] (120 kg/ha is an amount: a
       setting)
    2) confusing: "Which place did the Ellery school win in the Northfield maths contest?" -> subjects ["Ellery
       school"], comparator "", measure "place" (the contest is the event: a setting)
       "Is coating Duraseal more corrosion resistant than coating Zinclar?" -> subjects ["Duraseal", "Zinclar"],
       comparator "", measure "corrosion resistance"
    3) missing: "Which coatings were salt-spray tested in the studies?" -> subjects [], comparator "", measure ""
    """
    question: str = dspy.InputField()
    feedback: str = dspy.InputField(desc="'' or: parts of the last reply that are not written in the question")
    subjects: list[str] = dspy.OutputField()
    comparator: str = dspy.OutputField()
    measure: str = dspy.OutputField()


class DraftColumn(BaseModel):
    key: str
    question: str
    why: str
    type: str = "name"
    kind: str = "setting"
    value: str = ""
    quote: str = ""


class ReadColumns(dspy.Signature):
    """List the columns of the table that answers a question: the settings a result depends on.

    Input: question (the user's question); subjects and measure (already read from it; they are not columns);
    feedback ("" or the failed checks of your last reply).
    Output columns, each {key, question, why, type, kind, value, quote}:
    - key: a short snake_case name in your own words for the setting (e.g. "soil", "grade").
    - question: one short question you would ask the user about it; why: one line.
    - type: "number" for a single amount; "ordered" for an amount results can be sorted by (a time, a size, a depth,
      an amount given); "name" for a category (a group of people, a place, a configuration, a stage).
    - kind: "setting" for a condition under which a result was obtained; "result" for something else the question
      asks about the result besides its number (e.g. whether a difference is significant).
    - value and quote: when the question fixes the setting, value is the setting's value and quote the words around
      it, both copied exactly from the question (value inside quote); else both "".
    Make a column for every setting the question names, and for what the question asks to vary or compare ("over
    time", "as more fertiliser is added", "with and without irrigation": an open column, value ""). Subjects and the
    measure are not columns. Words that say where to look ("in the studies", "in any report", "reported") are not
    settings. Return [] when the question names no setting.

    Examples:
    1) normal, crops: question "What grain yield did Corvan give on clay soil at 60 kg/ha of nitrogen?", subjects
       ["Corvan"], measure "grain yield" -> [{"key":"soil","question":"Which soil?","why":"Yield differs by soil.",
       "type":"name","kind":"setting","value":"clay soil","quote":"on clay soil"},{"key":"nitrogen_rate","question":
       "Which nitrogen rate?","why":"Yield changes with the nitrogen given.","type":"number","kind":"setting","value":
       "60 kg/ha","quote":"at 60 kg/ha of nitrogen"}]
    2) normal, school: question "How do grade 4 pupils' reading scores with Pathway Reading develop over the school
       terms?", subjects ["Pathway Reading"], measure "reading score" -> [{"key":"grade","question":"Which grade?",
       "why":"Scores differ by grade.","type":"name","kind":"setting","value":"grade 4","quote":"grade 4 pupils"},
       {"key":"school_term","question":"Which terms?","why":"The question follows scores over the terms.","type":
       "ordered","kind":"setting","value":"","quote":""}]
    3) confusing (one subject under two settings; the question also asks whether the gap holds up): question "Is
       Corvan's grain yield different with and without irrigation, and does a statistical test confirm it?" ->
       [{"key":"irrigation","question":"Which irrigation conditions?","why":"The question compares with and
       without irrigation.","type":"name","kind":"setting","value":"","quote":""}, {"key":"test_result","question":
       "Does a test confirm the difference?","why":"The question asks it.","type":"name","kind":"result","value":"",
       "quote":""}]
    4) materials, trend: question "Does alloy AX-3's hardness rise or fall with annealing temperature, for 2 mm
       sheets cooled in air?" -> [{"key":"annealing_temperature","question":"Which temperatures?","why":"Hardness is
       followed over temperature.","type":"ordered","kind":"setting","value":"","quote":""}, {"key":
       "sheet_thickness","question":"Which thickness?","why":"Hardness differs by thickness.","type":"number","kind":
       "setting","value":"2 mm","quote":"for 2 mm sheets"}, {"key":"cooling","question":"Which cooling?","why":
       "Hardness depends on cooling.","type":"name","kind":"setting","value":"cooled in air","quote":"cooled in
       air"}]
    5) missing: question "How hard is alloy AX-3?" -> []; question "Which coatings were salt-spray tested in any of
       the studies?" -> [] (no setting: "salt-spray tested" is what the studies did, "in any of the studies" says
       where to look)
    """
    question: str = dspy.InputField()
    subjects: str = dspy.InputField(desc="the subjects read from the question (not columns)")
    measure: str = dspy.InputField(desc="the measure read from the question (not a column)")
    feedback: str = dspy.InputField(desc="'' or: failed checks of the last reply")
    columns: list[DraftColumn] = dspy.OutputField()


class PickBy(dspy.Signature):
    """Say which column a best, trend or effect answer is organised by.

    Input: question; type (best, trend or effect); subjects (read from the question); columns (JSON list of
    {key, type, value}; value "" = open); feedback ("" or the failed checks of your last reply).
    Output:
    - by: a key from columns, or "".
      trend: the ordered column the measure is followed over (never "").
      best: "" when the candidates are the subjects the question lists (two or more); else the column whose values
      are the candidates ("at which temperature is X hardest" -> the temperature column).
      effect: "" when two subjects (or a subject and a comparator) are compared; else the column whose two values are
      compared for one subject ("is X different with and without irrigation" -> the irrigation column).
    - new_key, new_type, new_question: only when by must be a column and none of the listed columns fits: a new open
      column (snake_case key, type name|number|ordered, one short question); else all "".
    - reason: one short line.

    Examples:
    1) trend, question "What happens to Pathway Reading pupils' reading scores over the school terms?", columns
       [{"key":"school_term","type":"ordered","value":""}] -> by "school_term"
    2) effect, question "Is Corvan's grain yield different with and without irrigation?", subjects ["Corvan"],
       columns [{"key":"irrigation","type":"name","value":""}] -> by "irrigation"
    3) best, question "Between Duraseal and Zinclar, which coating corrodes more slowly in salt spray?", subjects
       ["Duraseal", "Zinclar"] -> by "" (the subjects are the candidates)
    4) missing column, trend, question "Does Corvan's grain yield rise or fall as more nitrogen is given, on clay and
       on sandy soil?", columns [{"key":"soil","type":"name","value":""}] -> by "", new_key "nitrogen_rate",
       new_type "ordered", new_question "Which nitrogen rates?"
    """
    question: str = dspy.InputField()
    type: str = dspy.InputField()
    subjects: list[str] = dspy.InputField()
    columns: str = dspy.InputField(desc="JSON list of {key, type, value}")
    feedback: str = dspy.InputField(desc="'' or: failed checks of the last reply")
    by: str = dspy.OutputField()
    new_key: str = dspy.OutputField()
    new_type: str = dspy.OutputField()
    new_question: str = dspy.OutputField()
    reason: str = dspy.OutputField(desc="one short line")


class KnowName(dspy.Signature):
    """Say whether you know this name from your own knowledge, and if so define it in one plain line.

    Questions often contain new or made-up names. A name you cannot place is unknown, even when it sounds like a real
    one (a wheat variety with a farm-like name, an alloy with a code such as AX-3). known = true only when you can say a specific
    true fact about this exact name: what it is and what it is used for. When unknown, give definition "".

    Examples:
    1) name "phonics", role "subject" -> known true, definition "A way of teaching reading by linking letters to
       sounds."
    2) name "Corvan", role "subject" -> known false, definition "" (it sounds like a wheat variety, but you cannot
       place it); name "alloy AX-3", role "subject" -> known false, definition ""
    3) name "Vickers hardness", role "measure" -> known true, definition "A material's hardness, read from the size of
       the dent a diamond tip makes under a set load."
    """

    name: str = dspy.InputField()
    role: str = dspy.InputField(desc="subject | comparator | measure")
    question: str = dspy.InputField(desc="the question the name comes from")
    known: bool = dspy.OutputField()
    definition: str = dspy.OutputField(desc='one plain line, or "" when unknown')


class OtherNames(dspy.Signature):
    """List other names that mean exactly the same thing as this name: spellings, abbreviations, full forms, brand
    or code names that papers use for it. Give only names you are sure of. A broader or narrower thing is not another
    name (grain yield is not "biomass"; 0.2% proof stress is not "tensile strength"). Give [] when you know none.

    Examples:
    1) name "ultimate tensile strength" -> ["UTS", "tensile strength at break"]
    2) name "Vickers hardness" -> ["HV", "Vickers hardness number", "VHN"]
       (not "Brinell hardness" or "hardness": those are a different scale and a broader word)
    3) name "untreated plots" -> []
    """

    name: str = dspy.InputField()
    definition: str = dspy.InputField()
    synonyms: list[str] = dspy.OutputField(desc="other names, at most 8; [] when none")


class CheckNames(dspy.Signature):
    """Check each candidate: is it another name for exactly the same thing as `name`? Answer one true or false per
    candidate, in the same order. A broader thing, a narrower thing, a related measure or a unit is false.

    Examples:
    1) name "grain yield", candidates ["yield of grain", "straw yield"] -> [true, false]
    2) name "0.2% proof stress", candidates ["yield strength (0.2% offset)", "tensile strength", "Rp0.2",
       "proof stress at 0.5%"] -> [true, false, true, false]
    3) name "reading age", candidates [] -> []
    """

    name: str = dspy.InputField()
    definition: str = dspy.InputField()
    candidates: list[str] = dspy.InputField()
    same: list[bool] = dspy.OutputField(desc="one per candidate, same order")


class ReadUserNames(dspy.Signature):
    """The user was asked for other names of `name`. List the other names their answer gives, copied exactly from
    the answer. Give [] when the answer gives none.

    Examples:
    1) name "Corvan", answer "Seed catalogues sell it as CV-21." -> ["CV-21"]
    2) name "Pathway Reading", answer "I know no other names. Use the names in the question." -> []
    3) name "Duraseal", answer "It might be DS coat in some reports; otherwise I don't know." -> ["DS coat"]
    """

    name: str = dspy.InputField()
    answer: str = dspy.InputField()
    names: list[str] = dspy.OutputField(desc="copied from the answer; [] when none")


class Direction(dspy.Signature):
    """For a question that compares options (which one works best, or does one beat another), say whether a higher
    value of the measure is the better result. Use the question's wording first ("corrodes least" means lower is
    better, "largest" means higher is better), then your knowledge of the measure. Answer for the measured quantity
    itself: the papers' values are levels or signed changes of it (a reduction is a negative change), so a measure
    named "reduction in Y" or "increase in Y" is judged as Y.

    Examples:
    1) normal: question "Between Corvan and Ellery, whose grain yield is largest on clay soil?", measure "grain
       yield" -> true
    2) confusing ("more" is about the size of the change, the wording says a fall is wanted): question "Does
       Duraseal cut the corrosion rate by more than Zinclar does?", measure "corrosion rate" -> false
    3) confusing (the measure is named as a change): question "Is the drop in absence rate with the mentoring
       scheme bigger than in schools without it?", measure "drop in absence rate" -> false (a lower absence rate is
       wanted; a drop is written as a negative change)
    4) missing (no direction word; use knowledge): question "Which curing method works best for crack width?",
       measure "crack width" -> false (narrower cracks are better); question "Which nitrogen rate works best for
       Corvan's grain yield?", measure "grain yield" -> true
    """

    question: str = dspy.InputField()
    measure: str = dspy.InputField()
    higher_is_better: bool = dspy.OutputField()
    reason: str = dspy.OutputField(desc="one short line")
