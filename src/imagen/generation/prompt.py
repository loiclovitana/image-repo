Attribute = str | int | float | bool
Attributes = dict[str, Attribute]


class PromptError(Exception):
    def __init__(self, object_id: str, cause: str) -> None:
        super().__init__(f"Cannot render prompt for '{object_id}': {cause}")
        self.object_id = object_id
        self.cause = cause


def render_prompt(template: str, object_id: str, attributes: Attributes) -> str:
    try:
        return template.format(**attributes)
    except KeyError as e:
        raise PromptError(object_id, f"missing attribute {e}") from e
    except (IndexError, ValueError) as e:
        raise PromptError(object_id, f"invalid prompt template: {e}") from e
