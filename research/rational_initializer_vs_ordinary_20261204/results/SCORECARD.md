## Paired held-out scorecard

Normalized RMSE values; seeded delta is seeded minus ordinary. “Seed→winner” reports the seeded winner relative to its offered expression on held-out score. Full equations and work counters appear in [the complete CSV](scorecard.csv), [the pair CSV](paired-outcomes.csv), and [the JSON assessment](assessment.json).

| Task | Seed | Ordinary final | Seed offered | Seeded final | Seeded Δ ordinary | Seed → winner | Pair |
|---|---:|---:|---:|---:|---:|---|---|
| A | 202612401 | 0.0248477344 | 0.000562563583 | 0.000562563583 | -0.0242851708 | tie | seeded_better |
| A | 202612402 | 0.149327877 | 0.000562563583 | 0.000562563583 | -0.148765313 | tie | seeded_better |
| A | 202612403 | 0.0341710493 | 0.000562563583 | 0.000562563583 | -0.0336084857 | tie | seeded_better |
| A | 202612404 | 0.149327877 | 0.000562563583 | 0.000562563583 | -0.148765313 | tie | seeded_better |
| B | 202612411 | 0.00184110873 | 0.046985948 | 0.0210941094 | 0.0192530007 | improved | seeded_worse |
| B | 202612412 | 0.0478743424 | 0.046985948 | 0.0246098391 | -0.0232645033 | improved | seeded_better |
| B | 202612413 | 0.0103321592 | 0.046985948 | 0.0421344014 | 0.0318022422 | improved | seeded_worse |
| B | 202612414 | 0.187053076 | 0.046985948 | 0.046985948 | -0.140067128 | tie | seeded_better |

## Per-pair equations and divisor assessment

### Task A, seed 202612401

- Ordinary: `powi((sin((((-0.95383602942432688) * x0) + (x0 - 0.17917128580629335))) * (-3.9889349305643615)),2)`; normalized RMSE 0.0248477344; domain `valid_proven`.
- Offered initializer: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; seed-to-winner `tie`.

### Task A, seed 202612402

- Ordinary: `0.51820367003780332`; normalized RMSE 0.149327877; domain `valid_proven`.
- Offered initializer: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; seed-to-winner `tie`.

### Task A, seed 202612403

- Ordinary: `(0.51820367003825529 - (x0 * 0.25201469789134984))`; normalized RMSE 0.0341710493; domain `valid_proven`.
- Offered initializer: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; seed-to-winner `tie`.

### Task A, seed 202612404

- Ordinary: `0.51820367014645619`; normalized RMSE 0.149327877; domain `valid_proven`.
- Offered initializer: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; seed-to-winner `tie`.

### Task B, seed 202612411

- Ordinary: `((x0 - (-0.35577965952571633)) * ((((x0 - 0.25577570036544739) * x0) * (-0.30602088491394952)) - (-0.84230917329361998)))`; normalized RMSE 0.00184110873; domain `valid_proven`.
- Offered initializer: `(((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2))) / 1.0)`; normalized RMSE 0.046985948; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `((x0 - (-0.38682942539296)) * (powi((-0.90757675983982344),2) + ((-0.23021096795425927) * powi(x0,2))))`; normalized RMSE 0.0210941094; domain `valid_proven`; seed-to-winner `improved`.

### Task B, seed 202612412

- Ordinary: `((x0 / 1.4824133984404) + 0.28879529752886218)`; normalized RMSE 0.0478743424; domain `valid_proven`.
- Offered initializer: `(((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2))) / 1.0)`; normalized RMSE 0.046985948; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `((sin(((-3.365317989153207) - x0)) + (sin(6.3628866899277199) * powi((x0 + (-1.0589772713112453)),2))) / 1.0439760894299162)`; normalized RMSE 0.0246098391; domain `valid_proven`; seed-to-winner `improved`.

### Task B, seed 202612413

- Ordinary: `(((x0 - (x0 - 0.28879529752904604)) - (sin((sin(x0) * powi((x0 / 1.2580180212644672),2))) / (sin((-6.1162871837401394)) + powi(sin((x0 / (-0.6073022485909606))),2)))) + x0)`; normalized RMSE 0.0103321592; domain `uncertain`.
- Offered initializer: `(((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2))) / 1.0)`; normalized RMSE 0.046985948; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `sin((x0 + sin((0.33342998168996923 + ((-0.25575798376044978) * x0)))))`; normalized RMSE 0.0421344014; domain `valid_proven`; seed-to-winner `improved`.

### Task B, seed 202612414

- Ordinary: `(0.28879529752904409 + x0)`; normalized RMSE 0.187053076; domain `valid_proven`.
- Offered initializer: `(((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2))) / 1.0)`; normalized RMSE 0.046985948; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2)))`; normalized RMSE 0.046985948; domain `valid_proven`; seed-to-winner `tie`.
