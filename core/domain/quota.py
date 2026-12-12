"""Règle métier : nombre limité de demandes IA « coûteuses » par jour."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EtatQuota:
    utilises: int
    limite: int

    @property
    def restant(self) -> int:
        return max(self.limite - self.utilises, 0)

    @property
    def autorise(self) -> bool:
        return self.utilises < self.limite
