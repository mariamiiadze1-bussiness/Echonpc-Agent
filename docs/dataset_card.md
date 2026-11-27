# EchoNPC dialogue dataset card

## Summary

A small fictional set of 60 two-session reference scenarios for designing and later evaluating memory behavior for three original medieval dark-fantasy NPCs.

## Origin and composition

All examples are AI-assisted synthetic fictional dialogue authored for EchoNPC. The dataset is not collected from real players and contains no actual survey responses. It is split into 45 development/reference examples (15 per NPC) and 15 held-out evaluation examples (5 per NPC). Evaluation items should not be supplied as prompt examples to a future agent.

## Intended use

NPC behavior design, memory schema prototyping and scenario-based evaluation planning. This is not model training or fine-tuning data. No underlying AI model has been trained or fine-tuned on this dataset.

## Limitations and risks

The dialogue is short, English-only, synthetic, and deliberately constructed around a finite list of memory categories. It may encode author assumptions, omit cultural and accessibility perspectives, and fail to represent real player behavior. Synthetic outputs can contain inconsistencies despite structural checks. An evaluator must review narrative quality, factual grounding, privacy boundaries and fairness before integration.

## Separation from research

These fictional examples are separate from actual survey responses. Do not describe synthetic dialogue as user research. Actual survey findings must be analyzed and reported separately, using genuine responses and appropriate consent.

## External sources and licensing

No external dialogue or dataset was downloaded or incorporated. Hugging Face Datasets was named in the assignment as a discovery resource but was not used; no external dataset license is therefore asserted.

## Review status

A Python script checks structural constraints and bookkeeping. That check does not establish narrative quality, legal status, participant response, or future agent performance. Human review is required before final integration.
