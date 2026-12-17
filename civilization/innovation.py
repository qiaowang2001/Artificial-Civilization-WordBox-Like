"""Bounded compositional invention: deterministic environment evaluation, no LLM oracle."""
from dataclasses import dataclass, field

MATERIALS = ('wood', 'stone', 'fiber')
OPERATIONS = ('bind', 'sharpen', 'weave')
# Hidden environment mechanics, not exposed to agent policy.
AFFINITIES = {
    ('wood', 'stone', 'bind'): (1.7, 'harvesting'),
    ('stone', 'wood', 'sharpen'): (2.1, 'harvesting'),
    ('fiber', 'wood', 'weave'): (1.5, 'storage'),
    ('fiber', 'stone', 'bind'): (1.2, 'storage'),
}

@dataclass(frozen=True)
class Recipe:
    first: str
    second: str
    operation: str

    def __post_init__(self):
        if self.first not in MATERIALS or self.second not in MATERIALS or self.operation not in OPERATIONS:
            raise ValueError('Unknown material or operation')

    @property
    def key(self):
        return f'{self.first}+{self.second}:{self.operation}'


def evaluate(recipe: Recipe):
    """Physical world oracle; returns measurable effect and affordance."""
    if (recipe.first, recipe.second, recipe.operation) in AFFINITIES:
        return AFFINITIES[(recipe.first, recipe.second, recipe.operation)]
    # Failed combinations cost time/energy and provide no functional bonus.
    return (0.0, 'none')

@dataclass
class Knowledge:
    recipes: dict = field(default_factory=dict)  # recipe key -> effect
    provenance: dict = field(default_factory=dict)  # recipe key -> origin event

    def acquire(self, key, effect, origin):
        if effect <= self.recipes.get(key, 0.0):
            return False
        self.recipes[key] = effect
        self.provenance[key] = origin
        return True

    def best(self, purpose='harvesting'):
        return max((v for k, v in self.recipes.items() if evaluate(parse(k))[1] == purpose), default=0.0)


def parse(key):
    parts, op = key.split(':', 1)
    first, second = parts.split('+', 1)
    return Recipe(first, second, op)
