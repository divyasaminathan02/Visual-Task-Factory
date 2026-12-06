"""Reusable parameterized question templates for all 8 visual reasoning categories."""

from src.core.schemas import QuestionCategory


TEMPLATES: dict[QuestionCategory, list[str]] = {
    QuestionCategory.NUMERIC_GAUGE_READING: [
        (
            "What is the current numeric reading on the '{label}' gauge "
            "(indicated by the primary red needle)? Respond with only the number."
        ),
        (
            "Read the numeric value shown on the '{label}' digital display. "
            "Respond with only the number."
        ),
    ],
    QuestionCategory.TICK_MARK_INTERPRETATION: [
        (
            "On the '{label}' gauge, what numeric value does a single minor tick "
            "interval represent? Respond with only the number."
        ),
        (
            "How many minor tick intervals divide two consecutive major tick marks "
            "on the '{label}' gauge? Respond with only an integer."
        ),
    ],
    QuestionCategory.UNIT_IDENTIFICATION: [
        (
            "What is the primary measurement unit displayed on the '{label}' gauge? "
            "Respond with only the unit symbol or text (e.g., PSI, °C, bar, kPa, °F)."
        ),
    ],
    QuestionCategory.WARNING_INDICATOR_DETECTION: [
        (
            "List all currently active (illuminated) warning indicator labels at the "
            "bottom of the panel, separated by commas. If none are active, respond with 'NONE'."
        ),
        (
            "Is the '{text}' warning indicator currently active (illuminated)? "
            "Respond with 'true' or 'false'."
        ),
    ],
    QuestionCategory.SPATIAL_RELATIONSHIP: [
        (
            "What is the state ('green', 'amber', 'red', or 'off') of the status LED "
            "immediately to the right of '{left_label}'? Respond with only the state name."
        ),
        (
            "What is the exact label of the analog gauge positioned {ordinal} from the left? "
            "Respond with only the gauge label."
        ),
    ],
    QuestionCategory.MULTIPLE_GAUGE_COMPARISON: [
        (
            "Among the gauges measuring in {unit} ({labels}), which gauge currently "
            "shows the highest reading? Respond with only the exact gauge label."
        ),
        (
            "How many analog gauges on the panel currently have their primary red needle "
            "in the red 'danger' zone? Respond with only an integer."
        ),
    ],
    QuestionCategory.THRESHOLD_SAFETY_ZONE: [
        (
            "Which safety zone ('safe', 'caution', or 'danger') is the '{label}' gauge "
            "currently in? Respond with only one word: safe, caution, or danger."
        ),
    ],
    QuestionCategory.ADVERSARIAL_TRAP_INTERPRETATION: [
        (
            "Carefully inspect the scale direction and tick labels on the '{label}' gauge. "
            "What is the numeric value indicated by the primary red needle? "
            "Respond with only the number."
        ),
        (
            "The '{label}' gauge contains both a primary red needle and a secondary blue "
            "reference needle. What is the numeric reading of the primary red needle? "
            "Respond with only the number."
        ),
    ],
}
