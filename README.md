# evol-cooperation

A program developed for my bachelor's in Physics final project. With the user interface it is possible to look at the evolution of  populations with various cooperative behaviors organized in different spatial structures. It is lets the user obtain the raw data related to the population sizes at each time step. The populations evolve according to Moran's process under different game models.

The attached pdf explains all the theoretical details and includes an analysis of the results found, unfortunately this text is available only in spanish. In case of any doubt or interest please do not hesitate to contact me.

## Python re-implementation (2026)

The [`python/`](python/) folder holds a 2026 re-implementation of the thesis model as a Python package (`evolcoop`): the periodic lattice with the threshold and best-neighbour rules, the four islands with a Moran process, and the evolving network, plus the analytical conditions of chapter 3. It follows the thesis rather than the Java code, and its README lists where the 2016 Java code behaves differently. Seeded experiments write their figures and data to `python/results/`. The Java application above is unchanged.
