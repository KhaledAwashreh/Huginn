class TechEuError(RuntimeError):
    """Provider protocol or request failure."""


class TechEuBudgetExhausted(TechEuError):
    """The next provider request cannot start within the run deadline."""


BudgetExhausted = TechEuBudgetExhausted
