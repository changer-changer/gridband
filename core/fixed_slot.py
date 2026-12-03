"""Opt-in offline payment rule for already verified reveals; see FIXED_SLOT.md."""

from dataclasses import dataclass, field
from fractions import Fraction

from gridband import Forecast, loss


@dataclass(frozen=True)
class FixedSlotPayment:
    """Publish one immutable instance before forecasts. Budgets use a unit pool."""

    min_kw: int
    max_kw: int
    slots: tuple  # ((admitted identity, positive Fraction budget), ...)
    max_loss: Fraction = field(init=False)

    def __post_init__(self):
        if (type(self.min_kw) is not int or type(self.max_kw) is not int
                or not 0 <= self.min_kw < self.max_kw):
            raise ValueError("expected nonnegative, nondegenerate integer kW domain")
        if type(self.slots) is not tuple or not self.slots:
            raise ValueError("expected nonempty immutable slot tuple")
        identities = set()
        total = Fraction(0)
        for slot in self.slots:
            if type(slot) is not tuple or len(slot) != 2:
                raise ValueError("expected immutable (identity, budget) slot")
            name, budget = slot
            if type(name) is not str or not name or name in identities:
                raise ValueError("expected unique nonempty slot identity")
            if type(budget) is not Fraction or budget <= 0:
                raise ValueError("expected positive Fraction slot budget")
            identities.add(name)
            total += budget
        if total > 1:
            raise ValueError("slot budgets exceed unit pool")
        object.__setattr__(self, "max_loss", Fraction(self.max_kw - self.min_kw, 2))

    def settle(self, actual, reveals):
        """Return payments in roster order. Omit missing/invalid protocol reveals."""
        if type(actual) is not int or not self.min_kw <= actual <= self.max_kw:
            raise ValueError("actual outside frozen kW domain")
        if type(reveals) is not tuple:
            raise ValueError("expected immutable tuple of verified reveals")
        budgets = dict(self.slots)
        payments = dict.fromkeys(budgets, Fraction(0))
        seen = set()
        for reveal in reveals:
            if type(reveal) is not tuple or len(reveal) != 2:
                raise ValueError("expected immutable (identity, forecast) reveal")
            name, forecast = reveal
            if type(name) is not str or name not in budgets or name in seen:
                raise ValueError("unadmitted or repeated identity")
            if (type(forecast) is not Forecast or forecast.p10 < self.min_kw
                    or forecast.p90 > self.max_kw):
                raise ValueError("forecast outside frozen kW domain")
            seen.add(name)
            payments[name] = budgets[name] * (1 - loss(forecast, actual) / self.max_loss)
        return tuple(payments.items())
