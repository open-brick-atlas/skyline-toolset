"""Unverzerrte Reliefmodelle mit 8 mm Raster und 3,2 mm Plattenhöhe."""

from fractions import Fraction


def _positiv(wert):
    if type(wert) not in (int, float) or not wert > 0:
        raise ValueError("Positive Meterangabe erforderlich")
    return Fraction(str(wert))


def plattenstufe(meter_pro_noppe):
    """Meter je Platte bei derselben Skalierung in allen drei Richtungen."""
    stufe = _positiv(meter_pro_noppe) * 2 / 5
    return int(stufe) if stufe.denominator == 1 else float(stufe)


def pruefe(plan):
    """Prüft die deklarierten Einheiten. Die Geometrie prüft das Modellprojekt."""
    m = plan.get("massstab")
    if not isinstance(m, dict):
        raise ValueError("Keine Maßstabsangabe im Plan")
    xy = _positiv(m.get("meter_pro_noppe"))
    z = _positiv(m.get("meter_pro_platte"))
    if 5*z != 2*xy:
        raise ValueError(f"1× erfordert {float(2*xy/5):g} m je Platte bei {float(xy):g} m je Noppe")
    return {"faktor": 1, "nenner": float(xy * 125), "meter_pro_platte": float(z)}


def lagen_ueber_meer(dm, meter_pro_noppe):
    """Oberfläche in Dezimetern auf ganze Platten runden, halbe Stufen aufwärts."""
    if type(dm) is not int or dm < 0:
        raise ValueError("Nichtnegative ganzzahlige Höhe in Dezimetern erforderlich")
    schritt = 4 * _positiv(meter_pro_noppe)
    return (2*dm + schritt) // (2*schritt)
