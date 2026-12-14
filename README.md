# Scripture for business systems

How one Christian software engineer wrote his convictions down as rules for the AI tools that help run his
work and his correspondence, and then made the tools keep them.

> Speaking the truth in love (Ephesians 4:15).

This is a five-minute read. Everything after it is the detail: the rules, then the files that enforce them.

**Status: one person's working setup, shared as an example.** It has had one user. The verse chosen for each
rule is marked **proposed**: the pairings were first drafted with an AI assistant from his written
principles, and he has not yet confirmed each one. Corrections are welcome, most of all from pastors.

## The problem

An AI assistant can now draft email, answer messages, write code and release it. It is fast, and it is
confident. Left alone it will promise things in your name that you never agreed to, praise people you have
not met, state a hoped-for date as fact, send at midnight, and report work as done that nobody tested.

None of that is new. It is what any of us do when we hurry. Scripture already speaks to it: let your yes be
yes, speak the truth in love, be quick to hear, work as for the Lord, count the cost.

## The idea

Three layers. Each one is small.

1. **Scripture, then a rule in plain words.** Every rule names the passage it rests on, says what the tools
   must do, and keeps the reason. Example: *Let your yes be yes (Matthew 5:37). A message promises only what
   already exists.*
2. **A mechanism for each rule.** A rule on paper is forgotten by Friday. So each rule has something that
   checks it: a prompt the assistant must follow, a small script, or a gate the assistant cannot get past
   without a person's yes.
3. **The owner decides.** The tools guide and hold. They do not judge the heart, they do not preach, and
   they never put a verse in a message to someone else. Where a rule needs wisdom, the tool stops and asks.

## What it looks like in a day

| A moment | The rule | What actually happens |
|---|---|---|
| The assistant drafts a reply that says "I'll send samples next week" | Let your yes be yes (Matt 5:37) | The send gate blocks it. The draft is rewritten to say what exists now, or the owner is asked "this commits you to X: keep or cut?" |
| A draft says "I'm so excited about your mission" and he never said so | Words from your own heart (Matt 12:34) | A script lists the line as a heart claim. It stays only if it is true of him. |
| A status note says "it ships this week" while work is unfinished | Hold plans humbly (James 4:13-15) | The draft check suggests "plan is to ship this week" and gives one line to learn from. |
| Any message is ready to go | Truth in love (Eph 4:15) | Nothing sends without his yes on the exact text, shown in full. |
| It is 10 pm | Love your neighbor (Mark 12:31) | Email waits for the morning window. |
| A new subscription, a giving change, a loan offer | Count the cost (Luke 14:28) | The assistant pauses and asks, whatever the amount. It never moves money on its own. |
| Code is ready to release | Work as for the Lord (Col 3:23) | One release path that runs the tests first. The production decision stays with a person. |
| A question about people, church or purpose | Quick to hear (Prov 18:13, James 1:19) | The assistant asks him questions before it writes anything. |

## What we have learned so far

- **Most rules began as a mistake.** A promise that went out, a late-night send, a claim nobody checked.
  Each one was written down the same day with the reason, then given a check. Without the reason, a rule
  gets argued away. Without a check, it gets forgotten.
- **Guide, do not block, on matters of the heart.** The draft check returns at most three lines, or nothing.
  Most drafts pass in silence. Hard blocks are kept for a few plain things a script can truly know: a
  promise, the hour, a missing yes.
- **Faith shapes the message without appearing in it.** To a coworker or a vendor the principle is applied
  silently: kinder, more honest, more humble. No religious words are added.
- **The tool is not a pastor.** Questions of calling, sin, church and doctrine go to the people God has
  placed over you. The prompts say so.
- **These add to the AI's own safety rules.** They never replace or loosen them.

## What is in this folder

| Read | For |
|---|---|
| [RULES.md](RULES.md) | Every rule: the passage (proposed), the rule in plain words, the mechanism |
| [AT-WORK.md](AT-WORK.md) | How the same rules shape a software team's daily work |
| [principles/principles.md](principles/principles.md) | 26 principles for speech, honesty, humility, work, neighbor, church and money |
| [prompts/](prompts/) | The exact instructions the assistant follows for a draft and for a money step |
| [checks/](checks/) | Two small scripts: phrases to reread, and plain language for the reader |
| [hooks/](hooks/) | The send gate and the release guard |
| [coordination/](coordination/) | Leases and a ledger, so nothing is worked twice or sent twice |
| [SOURCES.md](SOURCES.md) | Where each file came from, what was removed, how it was checked |

If you are a pastor or a founder, read [RULES.md](RULES.md) and
[principles/principles.md](principles/principles.md). You do not need to install anything to judge whether
this is sound.

If you are a developer: Python 3.9 or newer, no packages. Run `make check`.

## What is not here

His own facts, the people and groups he writes to, his employer, his church, his amounts and the stories
behind each rule were removed on purpose. Your convictions and your people are yours to write down.

## What this is not

- Not accountability software. It only looks at text and actions the assistant is about to produce.
- Not a doctrine statement. It is one believer's reading, from an evangelical Protestant conviction that
  Scripture is the final authority.
- Not proven. No study shows it makes anyone more truthful or more loving. A phrase list cannot read a
  heart, and a model can be wrong.
- Not a claim that a business run this way will prosper. The aim is faithfulness.

## Licence

- The pages written for this folder (`README.md`, `RULES.md`, `AT-WORK.md`, `SOURCES.md`) are under
  [CC BY 4.0](LICENSE-CC-BY-4.0): share and adapt them, with credit.
- Everything else (scripts, hooks, prompts and the principles list, which come from the author's two MIT
  projects) is under the [MIT licence](LICENSE).

Details are in [SOURCES.md](SOURCES.md). Scripture is cited by reference only; no Bible text is included.

## Feedback

Please [open an issue](https://github.com/open-scripture-systems/scripture-for-systems/issues): a verse used out of
context, a rule that is missing or wrong, a check that misfired, or a question.

## 日本語

一人のクリスチャンのエンジニアが、自分の確信を AI ツールのルールとして書き、それを守らせる仕組みを作った記録です。
