// Simuliertes Abkühlen für zwei deckungsgleiche, vollständig belegte Plattenlagen.
// Rechtecke der dritten Lage bleiben beim Umbau fest. Alle Indizes sind nullbasiert.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <limits>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;

struct Plate {
    int id, w, h, start = 0;
};

struct Layer {
    vector<int> owner; // 0 außen, -1 im offenen Ausschnitt, sonst Plattenindex
    vector<Plate> parts{{0, 0, 0}};
    int count() const { return static_cast<int>(parts.size()) - 1; }
};

struct Base { Layer layers[2]; };

struct Score {
    int parts = 0, seams = 0, bridges = 0, extra = 0, groups = 0, above = 0;
    vector<int> targets;
};

int width, height, budget;
vector<Plate> types;
vector<int> mask;
vector<pair<int, int>> above;
mt19937 rng;

int choose(int n) { return rng() % n; }
double uniform() { return rng() / 4294967296.; }

void require(bool valid, const char* message) {
    if (!valid) throw runtime_error(message);
}

template<class Visit>
void cells(Plate r, Visit visit) {
    for (int j = 0; j < r.h; ++j)
        for (int i = 0; i < r.w; ++i)
            visit(r.start + i + j * width);
}

// Ein umlaufender Rand aus Nullen vereinfacht Nachbarschaftsabfragen.
Layer read_layer(bool fixed) {
    int count;
    cin >> count;
    require(count >= (fixed ? 0 : 1) && count <= width * height, "Ungültige Teilezahl");
    Layer l;
    l.owner.resize(width * height);
    for (int i = 1; i <= count; ++i) {
        Plate r;
        int x, y;
        cin >> r.id >> x >> y >> r.w >> r.h;
        require(r.id > 0 && r.w > 0 && r.w < width && r.h > 0 && r.h < height &&
                x >= 0 && x <= width-2-r.w && y >= 0 && y <= height-2-r.h,
                "Außerhalb des Rasters");
        require(fixed || any_of(types.begin(), types.end(), [&](Plate t) {
            return t.id == r.id && t.w == r.w && t.h == r.h;
        }), "Kein Eintrag im Plattenkatalog");
        r.start = (y + 1) * width + x + 1;
        l.parts.push_back(r);
        cells(r, [&](int p) {
            require(!l.owner[p], "Überlappung");
            l.owner[p] = i;
        });
    }
    return l;
}

Base read_model() {
    cin.exceptions(ios::failbit | ios::badbit);
    int n;
    cin >> width >> height >> n;
    require(width > 0 && width <= 1024 && height > 0 && height <= 1024 &&
            n > 0 && n <= 1024, "Ungültige Raster- oder Kataloggröße");
    width += 2;
    height += 2;
    types.resize(n);
    for (Plate& r : types) {
        cin >> r.id >> r.w >> r.h;
        require(r.id > 0 && r.w > 0 && r.w <= 1024 && r.h > 0 && r.h <= 1024,
                "Ungültiges Plattenformat");
    }
    Base s{{read_layer(false), read_layer(false)}};
    Layer top = read_layer(true);
    for (int p = 0; p < width * height; ++p) {
        const bool present = s.layers[0].owner[p] != 0;
        require(present == (s.layers[1].owner[p] != 0), "Unterschiedliche Grundrisse");
        if (present) mask.push_back(p);
        if (!top.owner[p]) continue;
        require(present, "Fehlende Auflage in Lage 3");
        for (int q : {p+1, p+width})
            if (top.owner[q] && top.owner[q] != top.owner[p]) above.emplace_back(p,q);
    }
    return s;
}

void write_model(const Base& s) {
    cout << '[';
    for (int z : {0, 1}) {
        if (z) cout << ",\n";
        cout << '[';
        const Layer& l = s.layers[z];
        for (int i = 1; i <= l.count(); ++i) {
            if (i > 1) cout << ',';
            const Plate r = l.parts[i];
            cout << "[\"" << r.id << "\"," << r.start % width - 1 << ','
                 << r.start / width - 1 << ',' << r.w << ',' << r.h << ']';
        }
        cout << ']';
    }
    cout << "]\n";
}

// Eine Kante pro Plattenpaar, mit der Anzahl seiner gemeinsamen Noppen.
// Brücken per Tiefensuche. Mehrfachkontakte überstehen den Ausfall einer Noppe.
struct Graph {
    struct Edge { int to, next, contacts, cell; };
    vector<Edge> edges{{}, {}};
    vector<int> head, order, low;
    int tick = 0;
    void connect(int i, int j, int p) {
        int e = head[i];
        while (e && edges[e].to != j) e = edges[e].next;
        if (!e) {
            e = static_cast<int>(edges.size());
            edges.push_back({j, head[i], 0, p});
            edges.push_back({i, head[j], 0, p});
            head[i] = e;
            head[j] = e+1;
        }
        ++edges[e].contacts;
        ++edges[e+1].contacts;
    }
    void visit(int i, int back, Score& score) {
        order[i] = low[i] = ++tick;
        for (int e = head[i]; e; e = edges[e].next) {
            const Edge& edge = edges[e];
            const int j = edge.to;
            if (!order[j]) {
                visit(j, e^1, score);
                low[i] = min(low[i], low[j]);
                if (low[j] > order[i] && edge.contacts == 1) {
                    ++score.bridges;
                    // Zusatzkosten für weitere Teile im abgetrennten Suchzweig.
                    score.extra += min(8, tick - order[j]);
                    score.targets.push_back(edge.cell);
                }
            } else if (e != back || edge.contacts > 1) {
                low[i] = min(low[i], order[j]);
            }
        }
    }
    Score measure(const Base& s) {
        Score score;
        const Layer& a = s.layers[0];
        const Layer& b = s.layers[1];
        score.parts = a.count() + b.count();
        edges.resize(2);
        head.assign(score.parts+1, 0);
        order.assign(score.parts+1, 0);
        low.resize(score.parts+1);
        tick = 0;
        auto seam = [&](int p, int q) {
            if (a.owner[p] && b.owner[p] != b.owner[q]) {
                ++score.seams;
                score.targets.push_back(p);
            }
        };
        for (int i = 1; i <= a.count(); ++i) {
            const Plate r = a.parts[i];
            for (int y = 0; y < r.h; ++y) {
                int p = r.start + y*width;
                for (int x = 0; x < r.w; ++x, ++p) connect(i, b.owner[p]+a.count(), p);
                seam(p, p-1);
            }
            for (int x = 0; x < r.w; ++x) {
                int p = r.start + r.h*width + x;
                seam(p, p-width);
            }
        }
        for (int i = 1; i <= score.parts; ++i) {
            if (order[i]) continue;
            ++score.groups;
            visit(i, 0, score);
        }
        for (auto [p,q] : above)
            score.above += b.owner[p] != b.owner[q];
        return score;
    }
};

// Kleine Fenster um Schwachstellen. Ganze Platten aus dem Fenster entnehmen,
// gelegentlich die größten lassen. Anschließend die übrigen Platten neu nummerieren.
int remove_window(Layer& l, int p, int radius, vector<int>& free) {
    bool keep_large = choose(2);
    int x0 = p%width - choose(radius+1);
    int y0 = p/width - choose(radius+1);
    int x1 = x0 + radius + choose(2);
    int y1 = y0 + radius + choose(2);
    int kept = 0;
    for (int i = 1; i <= l.count(); ++i) {
        Plate r = l.parts[i];
        int x = r.start % width, y = r.start / width;
        if (x <= x1 && y <= y1 && x+r.w > x0 && y+r.h > y0 &&
            (!keep_large || r.w*r.h <= 32 || l.owner[p] == i)) {
            cells(r, [&](int q) {
                free.push_back(q);
                l.owner[q] = -1;
            });
        } else {
            l.parts[++kept] = r;
            if (kept != i) cells(r, [&](int q) { l.owner[q] = kept; });
        }
    }
    int removed = l.count() - kept;
    l.parts.resize(kept+1);
    return removed;
}

// Ein zufällig orientierter Durchlauf belegt den Ausschnitt neu. Die lokale
// Rangfolge begünstigt Fläche, überbrückte Fugen und versetzte Außenkanten.
bool retile(Base& s, int side, int p, int radius, bool first) {
    Layer& l = s.layers[side];
    const auto& other = s.layers[1-side].owner;
    vector<int> free;
    int removed = remove_window(l, p, radius, free);
    int sx = choose(2) ? 1 : -1;
    int sy = choose(2) ? 1 : -1;
    int dx = choose(2) ? 1 : width;
    int dy = dx == width ? 1 : width;
    dx *= sx;
    dy *= sy;
    int fx = choose(2)+1;
    int fy = choose(2)+1;
    double noise = 1 + 3*uniform();
    double alpha = .18 + .95*uniform();
    double beta = uniform();
    int placed = 0;
    while (!free.empty()) {
        int rank = numeric_limits<int>::max(), u = 0;
        for (size_t i = 0; i < free.size();) {
            int q = free[i];
            if (l.owner[q] != -1) {
                free[i] = free.back();
                free.pop_back();
                continue;
            }
            ++i;
            int k = (q%width)*dx + (q/width)*dy;
            if (k < rank) { rank = k; u = q; }
        }
        if (free.empty()) break;
        Plate best{};
        double value = -numeric_limits<double>::infinity();
        for (Plate r : types) {
            int x = u%width - (sx<0 ? r.w-1 : 0);
            int y = u/width - (sy<0 ? r.h-1 : 0);
            if (x < 1 || x+r.w >= width || y < 1 || y+r.h >= height) continue;
            r.start = x + width*y;
            if (l.owner[r.start] != -1 || l.owner[r.start+r.w-1+(r.h-1)*width] != -1) continue;
            int joins = 0, aligned = 0;
            bool available = true;
            for (int j = 0; j < r.h && available; ++j) {
                for (int i = 0; i < r.w; ++i) {
                    int q = r.start+i+j*width;
                    if (l.owner[q] != -1) { available = false; break; }
                    if (i && other[q] != other[q-1]) ++joins;
                    if (j && other[q] != other[q-width]) ++joins;
                }
            }
            if (!available) continue;
            auto check = [&](int q, int d) {
                if (l.owner[q+d] && other[q] != other[q+d]) ++aligned;
            };
            for (int j = 0; j < r.h; ++j) {
                int q = r.start+j*width;
                check(q,-1);
                check(q+r.w-1,1);
            }
            for (int i = 0; i < r.w; ++i) {
                int q = r.start+i;
                check(q,-width);
                check(q+(r.h-1)*width,width);
            }
            double score = r.w*r.h*alpha + joins*beta - aligned*1.25
                         + noise*uniform() + .2*(fx*r.w+fy*r.h);
            if (score > value) { best = r; value = score; }
        }
        if (!best.id) return false;
        l.parts.push_back(best);
        cells(best, [&](int q) { l.owner[q] = l.count(); });
        if (++placed > removed+4) return false;
    }
    return !first || placed != removed || removed > 1;
}

int main(int argc, char** argv) try {
    require(argc == 8, "Usage: sockelsuche seed attempts part_cost bridge_cost temperature top_cost budget");
    rng.seed(stoul(argv[1]));
    int attempts = stoi(argv[2]);
    double part = stod(argv[3]), bridge = stod(argv[4]);
    double temperature = stod(argv[5]), top = stod(argv[6]);
    budget = stoi(argv[7]);
    require(attempts > 0 && budget > 0 && budget <= 4000 &&
            part >= 0 && bridge >= 0 && temperature > 0 && top >= 0 &&
            isfinite(part + bridge + temperature + top), "Ungültige Suchparameter");
    Base s = read_model();
    require(s.layers[0].count()+s.layers[1].count() <= budget, "Start überschreitet das Limit");
    Graph graph;
    auto cost = [&](const Score& m) {
        return m.parts*part + m.seams + bridge*m.bridges + .6*m.extra
             + 15*(m.groups-1) + max(0, m.parts-budget)*3 + top*m.above;
    };
    Base best = s, trial;
    Score current = graph.measure(s), optimum = current;
    require(current.groups == 1, "Start ist nicht zusammenhängend");
    for (int i = 0; i < attempts; ++i) {
        double t = temperature * pow(.06, static_cast<double>(i)/attempts);
        auto& targets = current.targets;
        int p = !targets.empty() && choose(3) ? targets[choose(targets.size())]
                                              : mask[choose(mask.size())];
        trial = s;
        int side = choose(2);
        int radius = choose(7)+1;
        if (!retile(trial, side, p, radius, true)) continue;
        if (!choose(7) && !retile(trial, 1-side, p, radius, false)) continue;
        if (trial.layers[0].count()+trial.layers[1].count() > budget+30) continue;
        Score q = graph.measure(trial);
        if (cost(q) > cost(current) && uniform() >= exp((cost(current)-cost(q))/t)) continue;
        current = q;
        swap(s, trial);
        if (q.groups == 1 && q.parts <= budget && cost(q) < cost(optimum)) {
            optimum = q;
            best = s;
        }
    }
    cerr << "Platten " << optimum.parts << ", Fugen 1-2 " << optimum.seams
         << ", Fugen 2-3 " << optimum.above << ", Einzelkontakte " << optimum.bridges << '\n';
    write_model(best);
    return 0;
} catch (const exception& e) {
    cerr << e.what() << '\n';
    return 1;
}
