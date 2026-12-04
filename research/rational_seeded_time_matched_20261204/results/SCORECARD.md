# Paired time-matched scorecard

Metric: held-out RMSE divided by `max(1, training-target RMS)`; numerical recovery is `<= 1e-6`. Seeded-vs-ordinary ties use absolute normalized-error difference `<= 1e-12`. All winners were frozen before held-out scoring.

| Task | Seed | Ordinary winner NRMSE | Seed offered NRMSE | Seeded winner NRMSE | Seeded vs ordinary | Winner vs offered seed | Ordinary / seeded recovery |
|---|---:|---:|---:|---:|---|---|---|
| A | 202612501 | 8.95969e-08 | 0.000398962 | 6.63388e-09 | seeded_better | improved | 1/1 |
| A | 202612502 | 1.89494e-07 | 0.000398962 | 7.7408e-08 | seeded_better | improved | 1/1 |
| A | 202612503 | 1.01731e-07 | 0.000398962 | 2.66034e-08 | seeded_better | improved | 1/1 |
| A | 202612504 | 1.43427e-05 | 0.000398962 | 1.19672e-13 | seeded_better | improved | 0/1 |
| B | 202612511 | 3.1586e-08 | 0.0272708 | 2.62334e-08 | seeded_better | improved | 1/1 |
| B | 202612512 | 3.64886e-08 | 0.0272708 | 1.95705e-07 | seeded_worse | improved | 1/1 |
| B | 202612513 | 1.21376e-07 | 0.0272708 | 3.64258e-08 | seeded_better | improved | 1/1 |
| B | 202612514 | 4.03985e-08 | 0.0272708 | 3.8477e-07 | seeded_worse | improved | 1/1 |

## Every run: status, work, time, domain

| Task | Seed | Arm | Process / stop | Candidates | Init work | Loss attempts | Fit-loss attempts | Target CPU s | Elapsed s | Offered domain | Winner domain |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|---|
| A | 202612501 | ordinary | completed / cancelled | 47564 | 0 | 832080 | 832080 | 75.738 | 100.320 | not offered | valid_proven |
| A | 202612501 | seeded | completed / cancelled | 35406 | 3689 | 740060 | 740060 | 83.827 | 100.305 | valid_proven | valid_proven |
| A | 202612502 | ordinary | completed / cancelled | 52739 | 0 | 731474 | 731474 | 76.403 | 100.325 | not offered | valid_proven |
| A | 202612502 | seeded | completed / cancelled | 41764 | 3689 | 745248 | 745248 | 76.098 | 100.315 | valid_proven | valid_proven |
| A | 202612503 | ordinary | completed / cancelled | 37775 | 0 | 780956 | 780956 | 76.166 | 100.334 | not offered | valid_proven |
| A | 202612503 | seeded | completed / cancelled | 43382 | 3689 | 768722 | 768722 | 77.500 | 100.364 | valid_proven | valid_proven |
| A | 202612504 | ordinary | completed / cancelled | 64565 | 0 | 1120027 | 1120027 | 76.631 | 100.306 | not offered | valid_proven |
| A | 202612504 | seeded | completed / cancelled | 83024 | 3689 | 898418 | 898418 | 76.067 | 100.315 | valid_proven | uncertain |
| B | 202612511 | ordinary | completed / cancelled | 34805 | 0 | 738285 | 738285 | 76.767 | 100.333 | not offered | valid_proven |
| B | 202612511 | seeded | completed / cancelled | 42119 | 3689 | 819862 | 819862 | 77.830 | 100.317 | valid_proven | valid_proven |
| B | 202612512 | ordinary | completed / cancelled | 29655 | 0 | 723681 | 723681 | 76.623 | 100.302 | not offered | valid_proven |
| B | 202612512 | seeded | completed / cancelled | 38119 | 3689 | 715767 | 715767 | 77.989 | 100.299 | valid_proven | valid_proven |
| B | 202612513 | ordinary | completed / cancelled | 33411 | 0 | 744684 | 744684 | 76.313 | 100.322 | not offered | valid_proven |
| B | 202612513 | seeded | completed / cancelled | 45178 | 3689 | 801126 | 801126 | 77.237 | 100.326 | valid_proven | valid_proven |
| B | 202612514 | ordinary | completed / cancelled | 36661 | 0 | 763196 | 763196 | 77.304 | 100.309 | not offered | valid_proven |
| B | 202612514 | seeded | completed / cancelled | 31354 | 3689 | 735560 | 735560 | 76.965 | 100.309 | valid_proven | valid_proven |

## Equations actually offered

### Task A

- Seed 202612501: admitted `True`; offered NRMSE 0.000398962; domain `valid_proven`.
  - Offered: `(((0.52642901076425797 + ((-0.26708661097701886) * x0)) + (0.088973086048372493 * powi(x0,2))) / (1.0 + ((-0.057750036680702256) * x0)))`
  - Winner: `(((3.0444924740292887 + sin((0.34652344090153314 + ((-0.10154220445160725) * powi(x0,2))))) + sin(((5.5811941457709446 + ((-0.92460526823817202) * x0)) + (((-0.0025460998881628874) + ((-0.00033549271655081679) * x0)) * powi(powi(x0,2),2))))) / (5.2067847229492914 + x0))`
- Seed 202612502: admitted `True`; offered NRMSE 0.000398962; domain `valid_proven`.
  - Offered: `(((0.52642901076425797 + ((-0.26708661097701886) * x0)) + (0.088973086048372493 * powi(x0,2))) / (1.0 + ((-0.057750036680702256) * x0)))`
  - Winner: `(((1.1416116332471538 + powi(((sin(6.2722249190735129) * x0) * x0),2)) + (x0 * (0.048315008117331977 + (0.00015989635717351852 * sin(powi(x0,2)))))) + sin(((-0.11874905149638561) + sin(((x0 + ((-1.4310764384990327) * x0)) + (-0.57580112719894549))))))`
- Seed 202612503: admitted `True`; offered NRMSE 0.000398962; domain `valid_proven`.
  - Offered: `(((0.52642901076425797 + ((-0.26708661097701886) * x0)) + (0.088973086048372493 * powi(x0,2))) / (1.0 + ((-0.057750036680702256) * x0)))`
  - Winner: `((0.52592589417274449 + ((-0.14473501230669397) * sin(x0))) + (((-1.9289940352976538) + sin(((0.96449614578573928 + (x0 * 0.05303517661405386)) * x0))) * ((0.047622308099833296 + (((-0.017718523217096736) + (0.0029159640444600754 * x0)) * x0)) * x0)))`
- Seed 202612504: admitted `True`; offered NRMSE 0.000398962; domain `valid_proven`.
  - Offered: `(((0.52642901076425797 + ((-0.26708661097701886) * x0)) + (0.088973086048372493 * powi(x0,2))) / (1.0 + ((-0.057750036680702256) * x0)))`
  - Winner: `(((1.2586027098504196 + ((powi(x0,2) * ((-0.09176225241857297) * x0)) - x0)) + ((0.38686131393291101 * x0) * x0)) / (2.3931178285887267 + (x0 * (((-0.066736183490067782) * powi(x0,2)) + (-0.82481751936255998)))))`
### Task B

- Seed 202612511: admitted `True`; offered NRMSE 0.0272708; domain `valid_proven`.
  - Offered: `(((0.26877667094304214 + (0.56913981490305388 * x0)) + ((-0.022288940792541925) * powi(x0,2))) / 1.0)`
  - Winner: `((((0.35636479177758834 + ((-0.00034336637794201634) * sin(x0))) * sin(((-3.1664927235213174) + ((-1.4778015362615338) * x0)))) - (0.3979113623947223 * x0)) + (1.7304663972641174 * sin((0.15087393364589435 + (0.32713812719975782 * x0)))))`
- Seed 202612512: admitted `True`; offered NRMSE 0.0272708; domain `valid_proven`.
  - Offered: `(((0.26877667094304214 + (0.56913981490305388 * x0)) + ((-0.022288940792541925) * powi(x0,2))) / 1.0)`
  - Winner: `(((0.39017686211846697 + ((sin(x0) * x0) * ((0.015887424184060746 * sin(x0)) + ((-0.11992690802665597) * x0)))) + (x0 * sin(((1.6277538515663617 + (0.51825526559994795 * x0)) + (sin(x0) * 0.096108421873365227))))) / 1.4506588985587314)`
- Seed 202612513: admitted `True`; offered NRMSE 0.0272708; domain `valid_proven`.
  - Offered: `(((0.26877667094304214 + (0.56913981490305388 * x0)) + ((-0.022288940792541925) * powi(x0,2))) / 1.0)`
  - Winner: `((0.70418981185832807 + (x0 * (-0.041801245747276235))) * ((0.38195034981479309 + x0) + (((0.0041922360800172587 + (x0 * (-0.11027289627959276))) + (((-0.17616786201027096) + (x0 * (-0.0033907547751141614))) * sin(((-0.11905049485072852) + x0)))) * powi(x0,2))))`
- Seed 202612514: admitted `True`; offered NRMSE 0.0272708; domain `valid_proven`.
  - Offered: `(((0.26877667094304214 + (0.56913981490305388 * x0)) + ((-0.022288940792541925) * powi(x0,2))) / 1.0)`
  - Winner: `(((((sin(((-2.8784506354336532) + x0)) * (-0.68235072884006265)) - x0) + (sin((x0 + powi((-6.5101502732696153),2))) * x0)) + ((-0.11035716937238778) * powi((sin(((-5.4463334358975821) + x0)) - (-2.0539373439051078)),2))) / (-2.5487778701684429))`

## Ordinary-search winners

### Task A

- Seed 202612501: NRMSE 8.95969e-08; domain `valid_proven`; winner `((0.52592586275909881 - (x0 * (x0 * (x0 * 0.99609769309340168)))) - (((0.51091257806455304 + (x0 - (sin(x0) * 0.032559047296738794))) * x0) * (0.46308802201587024 - (x0 - (sin((x0 * 0.97588004551833407)) * (-0.03451363274552411))))))`
- Seed 202612502: NRMSE 1.89494e-07; domain `valid_proven`; winner `(((0.52592570060668353 + ((((-0.1897348158436899) + ((-0.9514092787776981) * x0)) + x0) * x0)) + (powi(sin((x0 * 0.3616154713482162)),2) * ((-0.02964942014482751) * sin(x0)))) + (((1.4866407603536933 - x0) * sin(x0)) * (-0.031522954092184897)))`
- Seed 202612503: NRMSE 1.01731e-07; domain `valid_proven`; winner `(powi((powi((0.85159117330717715 - (x0 * 0.057806638987916881)),2) + ((0.016533386063090252 - (powi(x0,2) * (-0.00041220521032434162))) * powi(x0,2))),2) - (powi(((-0.306264683841242) - (x0 * ((-0.067895120603319009) - (x0 * (-0.005172327462276736))))),2) * sin(x0)))`
- Seed 202612504: NRMSE 1.43427e-05; domain `valid_proven`; winner `(((x0 - (0.93302796867812987 * x0)) + ((x0 + ((x0 + 0.015771102783555098) - (x0 - ((-1.0024427815703547) * x0)))) * ((((-6.588773186799032) - x0) - powi(x0,2)) - powi(x0,2)))) * ((-5.0613114467684968) - x0))`
### Task B

- Seed 202612511: NRMSE 3.1586e-08; domain `valid_proven`; winner `((sin(((x0 - (x0 / 1.5290359276709846)) + 0.271339288241564)) + sin(((x0 - (x0 / 0.53944604797274731)) + (-0.017884893499128571)))) + sin(((x0 / 1.0976280890522054) + sin(((x0 - (x0 / 1.423930463016315)) + 0.018829673288174146)))))`
- Seed 202612512: NRMSE 3.64886e-08; domain `valid_proven`; winner `(((-0.42156525329331318) + sin(((((-8.8955417713056613e-05) * x0) - (-0.019819915465321431)) * powi(x0,2)))) * (1.2641248490845276 * ((((-0.051875235524026071) * x0) - 0.47672300366677567) + sin(((0.75994719494573126 * x0) - (x0 + (x0 - (-0.027990478290618341))))))))`
- Seed 202612513: NRMSE 1.21376e-07; domain `valid_proven`; winner `((((0.46902263001492944 + sin((1.2001260455553786 * x0))) + (x0 * (sin((x0 * (-1.0074777340621255))) + sin(x0)))) * 0.57345977771234613) + (x0 * (x0 * ((sin((1.2234061497509872 * x0)) * (-0.029745693735864085)) + (-0.019827081212885931)))))`
- Seed 202612514: NRMSE 4.03985e-08; domain `valid_proven`; winner `((((sin(((-1.5051195505370083) + x0)) * ((-3.4803551919647981) + x0)) + (-0.52668915465985411)) * ((0.016983011357282286 * (x0 * x0)) + (x0 * 0.056001349085573908))) + (0.25801512676819599 - ((-0.52334940029089971) * sin((0.020925113190628848 + x0)))))`

## Reproduction

Run `python3 research/rational_seeded_time_matched_20261204/source/verify_evidence.py` for read-only independent rescoring and pair-label verification. The exact Release executable is in `binaries/search_adapter.gz`; see `BUILD-RECIPE.md`. The bounded program and receipts are under `frozen/`; synthetic qualification attempts and receipts are under `rehearsal/`.
