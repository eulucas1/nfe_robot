from __future__ import annotations
from typing import Optional


def cfop_tipo(cfop: Optional[str]) -> Optional[str]:
    """Classifica CFOP por direção macro: 'entrada' (1xxx/2xxx) ou 'saida' (5xxx/6xxx)."""
    if not cfop:
        return None
    if cfop.startswith(("1", "2")):
        return "entrada"
    if cfop.startswith(("5", "6")):
        return "saida"
    # 3xxx e 7xxx são operações interestaduais ou de serviços específicos; tratamos por operação tpNF depois.
    return None


def cfop_consistente_com_operacao(cfop: Optional[str], operacao: Optional[str]) -> bool:
    """Retorna True se CFOP e operação (entrada/saida) fizerem sentido juntos."""
    t = cfop_tipo(cfop)
    return (t is None) or (operacao is None) or (t == operacao)
