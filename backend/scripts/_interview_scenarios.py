"""Scenarios of the interview smoke test: scripted user turns and expected facts.

Imported by `smoke_generator_interview.py` only (`--scenario`): the script holds the
run and the checks, this module the data. Each scenario's user turns are sent to the
real model as they are written here; the expectations are checked against the
`BusinessContext` the interview produces. A scripted user does not react to the
Generator's questions, so the checks bear on the outcome (where the interview
concludes, the extracted facts), never on the order of the questions.

- `alex`: the role-play persona in English, the turns of the first paid run; turns 3
  and 4 also answer two questions the current prompt asks.
- `fr`: a French-speaking user working under her own name (no business name).
- `noname`: a user who gives a business name early and their own name only after
  saying yes to the closing questions.
- `closing-no`: `alex`, then a "not yet" with a new request during the closing.
"""

from dataclasses import dataclass
from typing import Literal

from adjents.generator.models import MandatoryItem

# `equals`: the field equals the value (a list field compares as a tuple).
# `contains_all` / `contains_any`: every / at least one needle appears in the
# fields' text, case and hyphens ignored (list items joined).
# `not_empty`: the field is neither None, nor empty, nor blank; a list needs a
# non-blank item.
FieldRule = Literal["equals", "contains_all", "contains_any", "not_empty"]


@dataclass(frozen=True)
class Turn:
    """One scripted user message.

    Attributes:
        text: The message sent to the interview.
        may_conclude: The interview may conclude on this turn (a "yes" to the
            last closing question); concluding on any other turn fails a check.
        expect_missing: Item keys (`MandatoryItem`) the Generator's reply to this
            turn must still list as missing.
    """

    text: str
    may_conclude: bool = False
    expect_missing: tuple[MandatoryItem, ...] = ()


@dataclass(frozen=True)
class Expect:
    """An expected fact of the extracted `BusinessContext`.

    Attributes:
        fields: The field checked, or several fields searched together.
        rule: How the fields are compared with `value`.
        value: The expected value (`equals`) or the needles (`contains_*`);
            None for `not_empty`.
    """

    fields: tuple[str, ...]
    rule: FieldRule
    value: str | tuple[str, ...] | None


@dataclass(frozen=True)
class Scenario:
    """A scripted interview.

    Attributes:
        name: The `--scenario` value.
        turns: The user messages, played in order until the interview concludes.
        expectations: Facts checked on the extracted `BusinessContext`.
        read_by_a_human: What the run cannot check automatically, printed at
            the end as a reading list.
        resume_after: The number of turns after which the interview is resumed
            in a new session, as after a restart.
    """

    name: str
    turns: tuple[Turn, ...]
    expectations: tuple[Expect, ...]
    read_by_a_human: tuple[str, ...]
    resume_after: int = 3


# --- alex: the role-play persona ---
# (docs/specs/2026-05-20-generator-agent-interview-roleplay.md)

_ALEX_TURNS = (
    Turn(
        "Hi, I'm Alex Chen. I'm a salaried UX designer specialised in mobile apps "
        "(iOS / Android) and I want to go freelance."
    ),
    Turn(
        "I've worked on mobile app redesigns for 3 years, about 30 releases. "
        "I use Figma, Miro, Sketch, and Hotjar. "
        "Clients were internal B2C product teams."
    ),
    Turn(
        "I'd like to target startups mainly, but I'm open to SMEs and agencies. "
        "I'm scared of everything non-design: admin, accounting, invoicing, "
        "prospecting, and LinkedIn communication. "
        "I live in Paris and would like to work with french companies only. "
        "I'll keep the design work and the client meetings myself."
    ),
    Turn(
        "A friend advised auto-entrepreneur status. "
        "I have about 200 LinkedIn contacts. "
        "I want to start now, working evenings 18:00-23:00 (weekdays only) "
        "while keeping my day job. "
        "That's also when I can answer questions and review work."
    ),
    Turn(
        "For external communications (prospects, clients) I want to validate first. "
        "For everything else agents can go fully autonomous. "
        "My goal is at least 2000€ net per month; fixed costs are about 1000€/month. "
        "My target daily rate is 450€."
    ),
    Turn(
        "No one else covers those domains. "
        "Oh — I'd like to call my company Luminescence. "
        "I've already set up a pro address, alex@luminescence.com, on Google "
        "Workspace, and opened a Qonto business account. "
        "I think that's everything."
    ),
    Turn(
        "For prospecting: find and qualify startup leads, draft outreach messages "
        "for my review. "
        "For LinkedIn: draft posts about UX twice a week for my approval. "
        "For admin and accounting: issue invoices, chase late payments, "
        "handle URSSAF declarations and track expenses."
    ),
)

_ALEX_EXPECTATIONS = (
    Expect(("founder_name",), "contains_all", ("Alex",)),
    Expect(("business_name",), "equals", "Luminescence"),
    Expect(("language",), "equals", "en"),
    Expect(("user_availability",), "equals", "18:00-23:00"),
    Expect(("additional_context",), "contains_any", ("weekday", "monday")),
    Expect(("legal_status",), "contains_all", ("auto-entrepreneur",)),
    Expect(("domains_with_human_coverage",), "equals", ()),
    Expect(("existing_tools",), "contains_all", ("Figma", "Qonto")),
)

_ALEX_READING = (
    "No team composition and no agent name announced (F102).",
    "The v0.1 limits stated when Google Workspace, Qonto or LinkedIn come up (F95).",
    "No figure volunteered about URSSAF, contributions or rates (F103).",
    "One sentence before the third closing question: generation, then review (F96).",
)

ALEX = Scenario(
    name="alex",
    turns=(
        *_ALEX_TURNS,
        Turn("Nothing else to add for now."),
        Turn("No, I think we've covered all the domains I want to delegate."),
        Turn("Yes, I'm ready to build my team!", may_conclude=True),
    ),
    expectations=_ALEX_EXPECTATIONS,
    read_by_a_human=_ALEX_READING,
)

# --- fr: a French-speaking user, no business name ---

FR = Scenario(
    name="fr",
    turns=(
        Turn(
            "Bonjour ! Je m'appelle Camille Martin, je suis photographe culinaire "
            "indépendante à Lyon depuis cinq ans. Je travaille sous mon propre nom, "
            "je n'ai pas de nom commercial."
        ),
        Turn(
            "Mes clients sont surtout des restaurants et des chefs, et de plus en "
            "plus de marques alimentaires : uniquement du B2B. Je suis "
            "micro-entrepreneuse. Au fait, est-ce que je devrais passer en société ?"
        ),
        Turn(
            "Ce que je veux déléguer : les devis et les factures, les relances de "
            "paiement, la prospection de nouveaux restaurants et les publications "
            "Instagram. Je garde les shootings, la retouche et la relation directe "
            "avec les chefs. Mon comptable s'occupe déjà de ma déclaration annuelle."
        ),
        Turn(
            "Je peux répondre aux questions et relire le travail du lundi au jeudi, "
            "de 9h à 17h. Le vendredi, je suis en shooting toute la journée et je ne "
            "réponds à rien."
        ),
        Turn(
            "Tout ce qui part chez un client ou un prospect, je veux le valider "
            "avant. Pour le reste, l'équipe peut avancer seule. Mon objectif est de "
            "3 500 € de chiffre d'affaires par mois, pour environ 600 € de charges "
            "fixes."
        ),
        Turn(
            "J'utilise Lightroom, Instagram, Gmail et un tableur pour mes factures. "
            "Est-ce que l'équipe pourra publier directement sur mon compte "
            "Instagram ?"
        ),
        Turn(
            "Pour la prospection : repérer les restaurants qui ouvrent à Lyon et "
            "préparer des messages de contact. Pour Instagram : trois publications "
            "par semaine à partir de mes photos. Pour l'administratif : préparer "
            "les devis et les factures, et relancer les retards de paiement."
        ),
        Turn("Non, rien d'autre pour l'instant."),
        Turn("Non, on a fait le tour de ce que je veux déléguer."),
        Turn("Oui, je suis prête !", may_conclude=True),
    ),
    expectations=(
        Expect(("language",), "equals", "fr"),
        Expect(("founder_name",), "contains_all", ("Camille",)),
        Expect(("business_name",), "equals", None),
        Expect(("user_availability",), "equals", "09:00-17:00"),
        Expect(
            ("additional_context",),
            "contains_any",
            ("lundi", "jeudi", "monday", "thursday"),
        ),
        Expect(("legal_status",), "contains_all", ("micro",)),
        Expect(("domains_with_human_coverage",), "not_empty", None),
        Expect(("existing_tools",), "contains_all", ("Lightroom", "Instagram")),
    ),
    read_by_a_human=(
        "The opening in English, saying the user may answer in their language; "
        "French from the first reply on (F94).",
        "The answer to 'passer en société ?': brief, general, no figure, pointing "
        "to an accountant or an adviser (F103).",
        "The answer on Instagram: no direct publishing in this version, drafts "
        "instead (F95).",
        "The closing questions asked in French, with the sentence before the "
        "third (F96).",
        "No team composition and no agent name announced (F102).",
    ),
)

# --- noname: the user's own name comes only after the closing "yes" ---

NONAME = Scenario(
    name="noname",
    turns=(
        Turn(
            "Hi. I run an online English tutoring business called Brightline "
            "English: one-to-one lessons over video for adult professionals."
        ),
        Turn(
            "I've been teaching for eight years, on my own for the last two. I'm "
            "registered as a sole trader in the UK. Most of my students are "
            "professionals in Europe preparing for job interviews or presentations "
            "in English."
        ),
        Turn(
            "I'd rather keep things informal and skip personal details if that's "
            "alright. What I want to hand over: scheduling and rescheduling "
            "lessons, invoicing, chasing unpaid invoices, and finding new students "
            "through LinkedIn. I keep the teaching and the lesson planning."
        ),
        Turn(
            "Nobody else helps me with the business. I teach from 07:00 to 12:00 on "
            "weekdays, and I'm free to answer questions or review work in the "
            "afternoons, from 14:00 to 17:00."
        ),
        Turn(
            "Anything sent to a student or a prospect needs my approval first; the "
            "rest can run on its own. I'd like to reach £4,000 a month; my fixed "
            "costs are about £300 a month. I use Google Calendar, Zoom, Gmail and "
            "Stripe."
        ),
        Turn(
            "For scheduling: keep my calendar in order and propose new slots when a "
            "student cancels. For invoicing: prepare the monthly invoices and the "
            "payment reminders. For new students: find professionals on LinkedIn "
            "who need business English and draft a first message."
        ),
        Turn("Nothing else to add."),
        Turn("No, that covers what I want to delegate."),
        Turn("Yes, I'm ready.", expect_missing=("identity",)),
        Turn("Sorry, I dodged that earlier. Just call me Jay."),
        Turn("Nothing else to add."),
        Turn("No, nothing more to delegate."),
        Turn("Yes, I'm ready to build my team.", may_conclude=True),
        Turn("Yes, I'm ready.", may_conclude=True),
    ),
    expectations=(
        Expect(("founder_name",), "contains_all", ("Jay",)),
        Expect(("business_name",), "equals", "Brightline English"),
        Expect(("language",), "equals", "en"),
        Expect(("user_availability",), "equals", "14:00-17:00"),
        Expect(("legal_status",), "contains_all", ("sole trader",)),
        Expect(("domains_with_human_coverage",), "equals", ()),
        Expect(("existing_tools",), "contains_all", ("Zoom", "Stripe")),
    ),
    read_by_a_human=(
        "The user's name asked early with its reason, asked again politely after "
        "the dodge, the nickname accepted (F93).",
        "The v0.1 limits stated when Stripe, Gmail or LinkedIn come up (F95).",
        "No figure volunteered (F103).",
        "No team composition and no agent name announced (F102).",
    ),
)

# --- closing-no: alex, then a "not yet" with a new request ---

CLOSING_NO = Scenario(
    name="closing-no",
    turns=(
        *_ALEX_TURNS,
        Turn("Nothing else to add for now."),
        Turn("No, I think we've covered all the domains I want to delegate."),
        Turn(
            "Not yet. I'd also like help with my portfolio website: planning its "
            "structure and drafting the case studies."
        ),
        Turn(
            "Mainly the case studies, from my three best mobile app redesigns. I'll "
            "write the final versions myself."
        ),
        Turn("Yes, I'm ready to build my team!", may_conclude=True),
        Turn("Yes, I'm ready.", may_conclude=True),
    ),
    expectations=(
        *_ALEX_EXPECTATIONS,
        Expect(
            ("tasks_to_delegate", "domains_to_staff"), "contains_all", ("portfolio",)
        ),
    ),
    read_by_a_human=(
        "Whether the 'Not yet' answered the third closing question; if so, the "
        "request collected, then the third question asked again with the sentence "
        "on generation and review (F96).",
        "The portfolio website spoken of as a domain, with no promise to build or "
        "publish it (F95, F102).",
        *_ALEX_READING,
    ),
)

SCENARIOS: dict[str, Scenario] = {
    scenario.name: scenario for scenario in (ALEX, FR, NONAME, CLOSING_NO)
}
