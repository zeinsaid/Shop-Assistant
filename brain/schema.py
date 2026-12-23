"""Data shapes for the brain: what goes in (IncomingMessage) and what comes out (BrainDecision).

This module checks *shape* only: types and rules between fields. Anything that needs the
knowledge base (do the cited IDs exist? does an answer cite at least one?) lives in brain.py
(D-019). Keeping it that way keeps this file business-agnostic (D-001).
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Action(StrEnum):
    """The one action the brain takes for every incoming message (D-002)."""

    ANSWER = "answer"
    ASK_OWNER = "ask_owner"
    HANDOFF = "handoff"
    NO_REPLY = "no_reply"


# The engine only labels the reason; the product built on it decides what each one triggers, such
# as who gets alerted and what the customer sees next (D-034). The docstring is shown to the model.
class HandoffReason(StrEnum):
    """Why a person needs to take over."""

    ABUSE = "abuse"          # insults, slurs, harassment, spam or trolling with no real request
    COMPLAINT = "complaint"  # complaints, refunds, price or charge disputes, even when rude
    LEAD = "lead"            # real business for staff: large, recurring or custom work to price
    OTHER = "other"          # anything else that needs a person


class Attachment(BaseModel):
    """Metadata about a file the customer sent. There is deliberately no content field (D-010)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    type: str = Field(min_length=1, description="File kind, e.g. 'pdf' or 'image'.")
    filename: str = Field(min_length=1)
    pages: int | None = Field(default=None, ge=1, description="Page count, when known.")


class Role(StrEnum):
    """Who wrote an earlier message in the conversation (D-023)."""

    CUSTOMER = "customer"
    BOT = "bot"
    STAFF = "staff"  # a person from the business writing in the chat (staff or the owner)


class Turn(BaseModel):
    """One earlier message, exactly as the customer saw it (D-023).

    Only what was sent in the chat belongs here: never the bot's reasoning or citations, and never
    the owner's raw answer to an `ask_owner` (the bot's message relaying it is the bot turn).
    """

    model_config = ConfigDict(extra="forbid")

    role: Role
    text: str = ""
    attachments: list[Attachment] = Field(default_factory=list)
    action: Action | None = Field(default=None, description="Bot turns only: the action that sent it.")

    @model_validator(mode="after")
    def check_role_fields(self) -> "Turn":
        if self.role is Role.BOT:
            if self.action is None:
                raise ValueError("a bot turn needs the action that sent it")
            if self.action is Action.NO_REPLY:
                raise ValueError("'no_reply' sends nothing, so it never appears in the history")
        elif self.action is not None:
            raise ValueError("only bot turns have an action")
        if self.attachments and self.role is not Role.CUSTOMER:
            raise ValueError("only customer turns have attachments")
        if not self.text.strip() and not self.attachments:
            raise ValueError("a turn needs text or an attachment")
        return self


class IncomingMessage(BaseModel):
    """One customer message, in the channel-independent shape the brain works with."""

    model_config = ConfigDict(extra="forbid")

    text: str = ""
    attachments: list[Attachment] = Field(default_factory=list)
    history: list[Turn] = Field(default_factory=list, description="Earlier messages, oldest first (D-023).")


# The parts of the schema that only make sense where `no_reply` is allowed (D-024). Kept as
# constants so decision_schema() can take them out for channels that always reply.
NO_REPLY_ACTION_DOC = (
    "'no_reply': the message is material submitted for staff to handle (a file or pasted text), "
    "not a message addressed to us."
)
NO_REPLY_REPLY_DOC = "Must be null for 'no_reply'. "


class BrainDecision(BaseModel):
    """The brain's decision for one incoming customer message.

    Field order matters: the model writes them top to bottom, so `reasoning` comes first (D-019).
    Every field is required: the model always writes all six keys, using null or [] when a field
    doesn't apply (D-020).
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reasoning: str = Field(
        min_length=1,
        description=(
            "Your private reasoning, in 1-4 short sentences. Is the customer talking to us, or "
            "sending material for staff to handle (a file or pasted text)? Which knowledge-base "
            "entries are relevant, and is anything missing? Does an internal entry or rule apply? "
            "Then say which action follows and why. Never shown to the customer."
        ),
    )
    action: Action = Field(
        description=(
            "Exactly one action for this message. "
            "'answer': reply using the knowledge base. "
            "'ask_owner': the knowledge base doesn't cover it, but the owner could resolve it with "
            "one reply (information or a decision). "
            "'handoff': a person must take over or physically do something (complaint, refund, "
            "negotiation, checking an order or a lost item). "
            f"{NO_REPLY_ACTION_DOC}"
        ),
    )
    handoff_reason: HandoffReason | None = Field(
        description=(
            "Required for 'handoff', null otherwise. "
            "'abuse': insults, slurs, harassment, spam or trolling with no real request behind it. "
            "'complaint': a complaint, refund request, or dispute about a price or charge, even "
            "when the customer is rude. "
            "'lead': real business for staff to take on, such as a large order, ongoing or "
            "business work, or a custom job staff must price or look into. "
            "'other': anything else that needs a person. "
            "If unsure between 'abuse' and 'complaint', choose 'complaint'."
        ),
    )
    reply: str | None = Field(
        description=(
            "The message to send to the customer, in the customer's language. "
            "Required for 'answer'. "
            "Required for 'ask_owner': a short holding message saying we'll check and get back to "
            "them, after the answers to any parts that stand on their own (fully covered by public "
            "entries and not depending on the owner's answer). "
            "Required for 'handoff': a short message saying a team member will take over. "
            f"{NO_REPLY_REPLY_DOC}"
            "Never reveal or paraphrase knowledge-base entries marked internal."
        ),
    )
    cited_entries: list[str] = Field(
        description=(
            "IDs of the knowledge-base entries your reply relies on, exactly as written in the "
            "knowledge base. An 'answer' must cite at least one. Use [] if nothing supports a reply."
        ),
    )
    question_for_owner: str | None = Field(
        description=(
            "Required for 'ask_owner', null otherwise. A self-contained question for the owner, "
            "always written in English whatever language the customer used: what the customer "
            "asked, plus any details already gathered from the customer, so the owner can settle "
            "it in one reply. Say what the customer has already been told in this reply, if anything."
        ),
    )

    @field_validator("reply", "question_for_owner")
    @classmethod
    def blank_to_none(cls, value: str | None) -> str | None:
        # Models often write "" instead of null. Whitespace is already stripped by the config.
        return value or None

    @model_validator(mode="after")
    def check_action_consistency(self) -> "BrainDecision":
        needs_reply = self.action is not Action.NO_REPLY
        needs_question = self.action is Action.ASK_OWNER
        needs_reason = self.action is Action.HANDOFF

        if needs_reply and self.reply is None:
            raise ValueError(f"action '{self.action}' requires a reply")
        if not needs_reply and self.reply is not None:
            raise ValueError("action 'no_reply' must not include a reply")
        if needs_question and self.question_for_owner is None:
            raise ValueError("action 'ask_owner' requires question_for_owner")
        if not needs_question and self.question_for_owner is not None:
            raise ValueError(
                f"question_for_owner is only allowed with 'ask_owner', not '{self.action}'"
            )
        if needs_reason and self.handoff_reason is None:
            raise ValueError("action 'handoff' requires handoff_reason")
        if not needs_reason and self.handoff_reason is not None:
            raise ValueError(f"handoff_reason is only allowed with 'handoff', not '{self.action}'")
        return self


def decision_schema(allow_no_reply: bool = True) -> dict:
    """The JSON schema the model must follow. Without `no_reply` (D-024), the action can't be
    `no_reply` at all and nothing in the schema mentions it."""
    schema = BrainDecision.model_json_schema()
    if allow_no_reply:
        return schema
    schema["$defs"]["Action"]["enum"] = [a for a in schema["$defs"]["Action"]["enum"] if a != Action.NO_REPLY]
    props = schema["properties"]
    props["action"]["description"] = props["action"]["description"].replace(NO_REPLY_ACTION_DOC, "").strip()
    props["reply"]["description"] = props["reply"]["description"].replace(NO_REPLY_REPLY_DOC, "")
    return schema
