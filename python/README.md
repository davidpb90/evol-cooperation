# evolcoop: the 2016 thesis model, re-implemented in 2026

A Python package that re-implements the model of the bachelor's thesis in this repository
(`../evol-cooperation.pdf`, in Spanish), following the thesis text rather than the 2016 Java
application in `../SpatialGame/`. The thesis has the theory and the analytics (chapters 1–3)
but no results chapter; the experiments here are a 2026 re-run of the original model.

## Install and run

Requires [uv](https://docs.astral.sh/uv/) and Python ≥ 3.12.

```sh
cd python
uv sync                                  # .venv with numpy, matplotlib, pytest, ruff
uv run pytest                            # tests
uv run ruff check src tests              # lint
uv run python -m evolcoop                # all experiments -> results/
uv run python -m evolcoop --quick        # tiny sizes, a smoke test in ~20 s
uv run python -m evolcoop --plots-only   # redraw from the sweep CSVs already in results/
```

All randomness comes from `numpy.random.SeedSequence([2016, experiment, seed])`, so a run
reproduces exactly on the same NumPy version.

## What each module implements

| Module | Contents | Thesis |
|---|---|---|
| `games.py` | payoff matrix `[[1, s], [t, 0]]`; game regions PD / HD / SH / Harmony; threshold `u = (1+s+t)/4`; Herz coefficients a, b, c, d; static-solution conditions (3.9), (3.10), (3.12) as functions of (s, t, θ); zero crossings m0[C], m0[D] and the game classes 1–4, 5a/5b, 6a/6b | 1.4, 2.1, 2.3, 3.1, 3.2 |
| `lattice.py` | L × L torus with the 8 Moore neighbours; fitness = average payoff of the 8 games; synchronous threshold rule (switch iff f < u); synchronous best-neighbour rule (fittest of self + 8, ties keep own strategy); Herz sign rule (3.5) and its noisy version (3.6); density; cluster index; period-2 (blinking) detection | 2.2.1, 2.3.1, 2.3.3, 3.1 |
| `islands.py` | 4 well-mixed islands; Moran birth–death (birth ∝ fitness, death uniform); ring migration 1→2→3→4→1 every step; game-fitness mode and the thesis's relative-fitness mode | 2.2.2, 2.3.2 |
| `network.py` | weighted complete graph (w = 1, no self-links); partners drawn ∝ w; reinforcement w_ij += payoff of i (Skyrms & Pemantle 2000); weights floored at ε; synchronous threshold rule | 2.2.3, 2.3.1 |
| `experiments.py`, `__main__.py` | seeded (s, t) sweeps, snapshots, time series, analytic overlays; PNG (2×) + SVG in a light and a dark theme, plus CSV/JSON | — |
| `plotting.py` | light theme, and a dark theme with transparent background and light text (#ede6d6) for the website | — |

Everything is vectorised with NumPy: a lattice step is a few `np.roll`s over a whole
ensemble of lattices (one per (s, t) point), and an island system is represented by its four
cooperator counts, which is exact for well-mixed islands.

### Useful identities (all tested)

* The Herz mean payoff `a = (R+S+T+P)/4` equals the threshold `u`, so the threshold rule
  `f < u` is exactly the Herz sign rule with `θ = a`.
* With `θ = a`, condition (3.9) reduces to `s + t ≤ −1`, which never holds in the sweep. In
  general, under this parametrisation, (3.9) holds iff `θ ≤ P = 0`, whatever s and t.
* Because `R = 1 > S = s` and `T = t > P = 0` everywhere in the sweep, only classes 5b and
  6a occur in the (s, t) square; θ decides which (dotted line in the analytic figures).

## Experiments and results (2026 re-run)

`uv run python -m evolcoop` took about 10 minutes on a 2019 Intel MacBook (sweeps: lattice
threshold 70 s, lattice best neighbour 209 s, network 238 s, islands 54 s; figures 40 s).
Each figure is in `results/` as `<name>.png` (200 dpi) and `<name>.svg`, plus `<name>-dark.*`
for dark pages (transparent background, light text). Parameters, seeds and runtimes are in
the JSON next to each figure and in `results/run.json`; the numbers are in the CSVs.

| Figure | Shows |
|---|---|
| `fig_heatmaps` (and `fig_heatmap_<structure>` one by one) | final cooperator density over the (s, t) square for lattice × threshold, lattice × best neighbour, network × threshold, islands × game fitness; dashed lines s = 0, t = 1 separate PD, HD, SH, Harmony (HG) |
| `fig_analytic_regions` | where (3.9), (3.10), (3.12) hold for θ = 0, 0.25 and θ = a, with the class 5b / 6a boundary |
| `fig_analytic_overlay_lattice_threshold` | the θ = a regions drawn over the threshold-rule heatmap (the threshold rule is the sign rule with θ = a) |
| `fig_oscillations_lattice_threshold` | threshold rule: share of sites flipping at each of the last 4 steps, and share of seeds whose whole lattice is in a period-2 cycle |
| `fig_cluster_index_lattice` | cluster index of the final lattice for both rules |
| `fig_snapshots_lattice_{threshold,best_neighbour}` | L = 100 lattices at steps 0, 1, 5, 150 for one point per game |
| `fig_timeseries_{lattice_threshold,lattice_best_neighbour,network_threshold,islands_game}` | density over time for the same four points (mean of 3 seeds; min/max in the CSV) |
| `fig_timeseries_islands_relative` | the thesis's relative-fitness mode, r = (1.2, 1.0, 0.9, 0.8) on islands 1–4 |

What the runs show (initial cooperator density 0.5; numbers are means over each quadrant
of the sweep):

* **Lattice, threshold rule.** Cooperation never disappears: about 0.46 in the PD quadrant,
  0.70 in SH, 0.67 in HD and 0.95 in Harmony. The rule depends on (s, t) only through
  integer thresholds on the number of cooperating neighbours, so the map is made of bands
  roughly parallel to t = s + 1; for example the HD point (0.5, 1.5) and the SH point
  (−0.5, 0.5) have exactly the same thresholds and the same dynamics. In the PD half
  (above t ≈ s + 1) 5–13 % of the sites keep flipping every step, but the lattice as a
  whole is not periodic; whole-lattice period-2 cycles appear only in a narrow band along
  the class 5b / 6a boundary t = s + 1 (θ = a). An all-defector lattice flips to all
  cooperators in one step (f = 0 < u), and all-cooperator lattices never change (f = 1 ≥ u).
* **Lattice, best neighbour.** Close to the published picture for unconditional imitation
  on a Moore lattice: Harmony and almost all of SH go to full cooperation; in PD cooperators
  survive in compact clusters only below a line running roughly from (s, t) = (−0.6, 1.05)
  to (0, 1.63) (densities up to 0.95 just above t = 1) and die out above it; HD keeps
  mixed, partly blinking states (22 % of the HD grid points end in a period-2 cycle).
* **Evolving network, threshold rule.** Qualitatively like the threshold-rule lattice but
  smoother and a little lower: about 0.42 in PD, 0.66 in SH, 0.63 in HD and 0.98 in
  Harmony; 7–12 % of players keep flipping outside Harmony.
* **Islands, game fitness.** Each island is well mixed, so the outcome is the replicator
  picture with drift: defectors take over the whole PD quadrant, Harmony goes to full
  cooperation, SH is bistable with the switch along t = s + 1 (risk dominance at initial
  density 0.5), and HD settles at the mixed equilibrium s / (s + t − 1) (e.g. 0.505 at (0.49, 1.49), where it
  predicts 0.500).
* **Islands, relative fitness.** With one migrant per island per Moran step, migration is as
  fast as reproduction and the four islands move together: the population behaves like one
  island with the mean relative fitness (here 0.975 < 1), and cooperators decline on every
  island, including the one with r = 1.2.
* **Analytics.** With θ = a, (3.9) holds nowhere; (3.10) holds in a triangle in the SH/PD
  corner (s ≤ −1/3) and (3.12) in a triangle in the HG/HD corner, where the simulations keep
  isolated defectors among cooperators (densities 0.8–0.95).

## Modelling choices the thesis leaves open

* Sizes: lattice L = 64 for sweeps and time series, L = 100 for snapshots; islands of 256
  individuals (as the Java default, (32/2)²); network N = 256 players (O(N²) memory).
* Steps: 150 synchronous steps on the lattice and the network; 200 generations of 256 Moran
  steps per island. Final density = mean over the last 20 steps (generations for islands),
  then over seeds.
* Seeds: 3 per (s, t) point; seed streams `SeedSequence([2016, experiment, seed])`.
* Grid: cell centres of a 41 × 41 grid on −1 < s < 1, 0 < t < 2 (21 × 21 for the network),
  so the open boundaries are never sampled (the odd grid does include the lines s = 0 and
  t = 1; `game_region` puts s = 0 in HD/HG and t = 1 in PD/HD).
* Initial state: each player cooperates independently with probability 0.5.
* Threshold rule: switch iff f < u (strict); f = u keeps the strategy, which matches the
  static condition (3.7), p ≥ 0.
* Best neighbour: self is included; if the best cooperator and the best defector in the
  neighbourhood are equally fit, the player keeps its strategy.
* Noisy sign rule: g(p) = tanh(β p), β a parameter.
* θ: the analytic overlay uses θ = a = u (equivalent to the threshold rule); θ = 0 and 0.25
  are shown for comparison.
* Islands: birth weight = average payoff − min(0, s) (the payoff shifted so the worst entry is
  0); uniform choice if all weights are 0; death uniform (the parent can die). Migration moves
  one random individual from each island to the next, simultaneously, so sizes stay fixed.
  Relative-fitness mode: cooperator weight r_k, defector weight 1.
* Network: each player makes k = 8 interactions per step (to match the lattice), partners
  drawn with replacement with probability w_ij / Σ w_il; only the initiator's weight w_ij is
  reinforced, by its own payoff; weights floored at ε = 10⁻³; no renormalisation.
* Oscillation measures: "blinking" = sites that flipped at each of the last 4 steps;
  "period 2" = the whole lattice equals itself two steps earlier but not one step earlier.

## Differences from the 2016 Java code

I checked each item below against `SpatialGame/src/mundo/Game.java` (and, where noted,
`SpatialGame/src/interfaz/GameGUI.java`). The Python package follows the thesis instead.

* **`defineNeighbors`: one neighbour lost, self counted in its place.** The loop writes
  `neighbors[i][j][k+3]` (row i, columns j−1, j, j+1) and `neighbors[i][j][k+5]` (row i+1),
  so slot 5 is written twice (the (i+1, j−1) neighbour is overwritten by (i, j+1)) and slot 4
  holds the cell itself. `calculateFitness` skips k = 4 and divides by 8, so every cell
  plays 7 neighbours (the lower-left one is missing) and its average is divided by 8. The
  thesis specifies 8 neighbours and the average of the 8 games.
* **`clusterIndex`** loops over all 8 slots, including slot 4 (the cell itself), and divides
  by `population² · 8`, i.e. by all cells rather than by the number of cooperators. Here the
  cluster index is the mean fraction of a cooperator's 8 neighbours that cooperate.
* **`updateStrategyComplex` (best neighbour) copies object references**:
  `temporal[i][j] = neighbors[i][j][k]` and then `cells[i][j] = temporal[i][j]`, so several
  lattice sites end up sharing one `Cell` object; a later `switchStrategy` or `setFitness`
  on one of them changes all of them. Here each site holds its own strategy.
* **`updateStrategy2`** (an extra rule, not in the thesis, used by `reqDataSimple2`) compares
  `neighbors[i][j][random].getStrategy()` (1 or 2) with `cells[i][j].getFitness()` (a
  double below the threshold u ≤ 1), which are never equal, so a cell below the threshold
  always copies a random slot, which may be slot 4 (itself) or the duplicated slot 5.
* **Islands (`moranProcess`, `playIsland`)**: no game is played. Each island has a fixed
  "relative fitness" used as a probability: one random number `prob` is drawn, and a randomly
  chosen reproducer reproduces only if it is a C and `prob < fitness` or a D and
  `prob > fitness`; otherwise another reproducer is drawn (same `prob`), at most 5 times,
  after which nothing happens. Migration uses one shared set of random indices for all four
  islands and assigns sequentially (`temp2[d] = temp1[r]`, then `temp3[d] = temp2[r]`, …),
  so the migrant is copied (it stays in its source island) and, when `d == r`, the
  individual that just arrived is passed on again. Offspring are object references too.
  Here: game-based fitness (or the thesis's relative fitness r as a proper Moran weight),
  and every step four independent random individuals move one island along the ring.
* **`reqDataIsland`** (GameGUI) accumulates `density2 = density1 + rho[1]` (and likewise
  for islands 3 and 4) instead of `density2 + rho[1]`, so the averaged densities written
  for islands 2–4 are wrong.
* **Network (`networkStructure`)**: the payoff is added to `matrix[i][j]` with no floor, so
  for s < 0 weights become negative (and those links can never be chosen again). Each pair is
  an independent Bernoulli trial with probability `w_ij / Σ w_ik`, so a player can have no
  interaction in a step; then `payoff[i] / num[i]` is 0/0 = NaN, the comparison with the
  threshold is false and the player never switches. After every step each row is
  normalised to sum 1, so the next payoffs (order 1) are added to probabilities of order
  1/N. Here weights are floored at ε = 10⁻³, each player makes exactly k = 8 interactions per
  step, and weights are not renormalised (probabilities are always `w / Σ w`).
* **Sizes and initial states**: `POPULATION = 32` (a 32 × 32 grid; islands are 16 × 16 =
  256 each); the constructor and the GUI's default `reset(0.1)` start with cooperator
  density 0.1; `resetCenter` hard-codes a 4 × 4 cooperator block at rows/columns 48–51,
  which is outside a 32 × 32 grid (it gives an all-defector lattice for L < 49).
* **Sweeps (`reqDataSimple`, `reqDataComplex`, GameGUI)** use `s = i/20 − 1`, `t = j/20` for
  i, j = 0..40, which includes the boundaries s = ±1, t = 0, 2 that the thesis excludes, and
  record the density of the final state only. The GUI's animation methods use hard-coded
  games: `playGame` (threshold rule) (s, t) = (1, 1), `playGameComplex` (best neighbour)
  (0.8, 1.7).

