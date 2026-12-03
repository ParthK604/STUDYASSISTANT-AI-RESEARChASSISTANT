from backend.guardrails.output_filter import (
    validate_output,
)

from backend.guardrails.validators import (
    IterationGuard,
    check_response_safety,
    validate_input,
)


iteration_guard = IterationGuard()


def validate_agent_input(
    query: str,
):

    return validate_input(query)


def validate_agent_output(
    answer: str,
):

    validation_error = validate_output(answer)
    if validation_error:
        return validation_error

    if not check_response_safety(answer):
        return "Unsafe response detected."

    return None


def validate_iterations(
    iterations: int,
) -> bool:

    return iteration_guard.check(
        iterations
    )