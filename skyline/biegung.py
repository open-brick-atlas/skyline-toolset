"""Vergleich im linearen Federmodell für die ersten beiden Sockellagen.

Jede starre Platte hat drei Freiheitsgrade u = (w, sx, sy). Die Auslenkung
am Kontakt p ist w + s·(p − Plattenmitte). Längen in Noppenabständen a,
Energie in k a² mit vertikaler Kontaktsteifigkeit k. Pro Noppe gilt

    2 E = (Differenz der Auslenkungen)² + beta |Differenz der Neigungen|².

Das sind bilaterale Federn ohne Spiel, Schlupf, Ablösung oder Zerstörung.
Die starre Platte vernachlässigt Eigenbiegung. beta = k_rot / (k a²) ist
ein freier Parameter. Ergebnisse sind weder kalibriert noch Traglasten.

Lastfall x legt an die äußersten Spalten links und rechts je ein verteiltes
Moment von −1 und +1 an, konjugiert zu sx. Die Randstreifen umfassen je ein
Fünftel der gesamten Breite, auf volle Spalten aufgerundet. Jede belegte Zelle
im jeweiligen Streifen erhält den gleichen Anteil, je zur Hälfte in Lage 1
und 2. Analog für y und die äußersten Zeilen. Die resultierende Kraft und
das gesamte Moment verschwinden für jeden Lastfall.
"""

import math

from .stabilitaet import _kopple, _lagen, _verbund


def _system(plan):
    try:
        import numpy as np
        from scipy.sparse import coo_matrix, kron
    except ImportError as exc:
        raise ValueError("Für die Biegungsanalyse werden NumPy und SciPy benötigt") from exc

    lagen, glatt, n = _lagen(plan, 2, nur_platten=True)
    a, b = lagen[1], lagen[2]
    if glatt or a.keys() != b.keys():
        raise ValueError("Zwei deckungsgleiche Lagen aus Platten erforderlich")
    orte = sorted(a)
    graph = [{} for _ in range(n)]
    for p in orte:
        _kopple(graph, a[p], b[p], 1, p)
    if _verbund(graph)["gruppen"] != 1:
        raise ValueError("Getrennte Baugruppen im Sockel")

    # Zellmitten mit gemeinsamem Ursprung. Die lokale Basis vermeidet große
    # Hebelarme bei Verschiebung des gesamten Modells im Bauplan.
    ids = np.array([[a[p], b[p]] for p in orte])
    x0, y0 = map(min, zip(*orte))
    xy = np.array([(x - x0, y - y0) for x, y in orte], dtype=float)
    mitte = np.zeros((n, 2))
    np.add.at(mitte, ids, xy[:, None, :])
    flaechen = np.bincount(ids.ravel())
    mitte /= flaechen[:, None]
    m = len(orte)
    last = np.zeros((3 * n, 2))
    for j in (0, 1):
        q = xy[:, j]
        breite = int(q.max()) + 1
        if breite < 2:
            raise ValueError("Beide Biegerichtungen benötigen mindestens zwei Noppen")
        rand = (breite + 4) // 5
        for sign, band in ((-1, q < rand), (1, q >= breite - rand)):
            pro_platte = np.bincount(ids[band].ravel(), minlength=n)
            last[1 + j :: 3, j] += sign * pro_platte / (2 * band.sum())

    # H erfasst die vertikale Relativbewegung. Die Drehfedern koppeln nur sx und sy.
    vorzeichen = np.array([1.0, -1.0])
    hebel = np.concatenate((np.ones((m, 2, 1)), xy[:, None, :] - mitte[ids]), axis=2)
    zeilen = np.arange(m)
    spalten = 3 * ids[:, :, None] + np.arange(3)
    h = coo_matrix(
        ((vorzeichen[:, None] * hebel).ravel(), (zeilen.repeat(6), spalten.ravel())),
        shape=(m, 3 * n),
    ).tocsr()
    differenz = coo_matrix(
        (np.tile(vorzeichen, m), (zeilen.repeat(2), ids.ravel())), shape=(m, n)
    ).tocsr()
    rotation = kron(differenz.T @ differenz, np.diag([0.0, 1.0, 1.0]), format="csr")
    # Eine Referenzplatte entfernt die drei starren Bewegungen. Die Prüfung
    # des vollen Gleichungssystems schließt auch diese drei Zeilen ein.
    frei = np.arange(3 * n) // 3 != flaechen.argmax()
    return orte, h.T @ h, rotation, last, frei


def _loese(system, beta):
    import numpy as np
    from scipy.sparse.linalg import splu

    if type(beta) not in (int, float) or not math.isfinite(beta) or beta <= 0:
        raise ValueError("beta muss endlich und positiv sein")
    _, vertikal, rotation, last, frei = system
    k = vertikal + beta * rotation
    u = np.zeros_like(last)
    try:
        u[frei] = splu(k[frei][:, frei].tocsc()).solve(last[frei])
    except RuntimeError as exc:
        raise ValueError("Steifigkeitsmatrix numerisch singulär") from exc
    c = last.T @ u
    norm = np.max(np.abs(last), axis=0)
    residuum = float(np.max(np.abs(k @ u - last) / np.where(norm > 0, norm, 1.0)))
    reziprok = float(abs(c[0, 1] - c[1, 0]) / (np.max(np.abs(c)) or 1.0))
    if (
        not np.isfinite(c).all()
        or not (residuum < 1e-6 and reziprok < 1e-7)
        or min(c.diagonal()) < 0
    ):
        raise ValueError("Numerische Kontrolle der Biegungsanalyse fehlgeschlagen")
    return {
        "beta": beta,
        "x": float(c[0, 0]),
        "y": float(c[1, 1]),
        "xy": float(c[0, 1]),
        "residuum": residuum,
        "reziprozitaet": reziprok,
    }


def analysiere(plan, *, beta=0.1):
    """x und y sind die Nachgiebigkeiten fᵀu, xy ist die Kreuzantwort fₓᵀuᵧ.

    residuum ist der maximale relative Gleichgewichtsfehler in der Maximumsnorm
    über beide Lastfälle. reziprozitaet misst die Differenz der Kreuzantworten
    relativ zum größten Eintrag der Nachgiebigkeitsmatrix.
    """
    return _loese(_system(plan), beta)


def vergleiche(vorher, nachher, betas=(0.01, 0.1, 1.0)):
    """Je beta die Nachgiebigkeiten und Quotienten neu/alt, bei Nenner null None."""
    a, b = _system(vorher), _system(nachher)
    if a[0] != b[0]:
        raise ValueError("Vergleich erfordert identische Sockelflächen")
    ergebnisse = []
    for beta in betas:
        alt, neu = _loese(a, beta), _loese(b, beta)
        relativ = {j: neu[j] / alt[j] if alt[j] else None for j in ("x", "y")}
        ergebnisse.append({"beta": beta, "vorher": alt, "nachher": neu, "relativ": relativ})
    return ergebnisse
