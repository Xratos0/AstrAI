# Geliştirme günlüğü

## Hız: başlangıç (Kepler-8, 2026-12-05 02:36)

- İndirme/arama süresi: 12.2 s
- Analiz süresi (normal mod, TPF yok): 285.9 s
- Sonuç: detected=True, period_days=3.5225

cProfile (analiz, kümülatif ilk 15):

```
10900481 function calls (10669250 primitive calls) in 285.890 seconds

   Ordered by: cumulative time
   List reduced from 3122 to 15 due to restriction <15>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1    0.002    0.002  285.891  285.891 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:719(analyze_segments)
        3    0.013    0.004  230.084   76.695 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:428(search_transit)
      108    0.024    0.000  229.297    2.123 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\astropy\timeseries\periodograms\bls\core.py:248(power)
      108  229.185    2.122  229.185    2.122 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\astropy\timeseries\periodograms\bls\methods.py:54(bls_fast)
        1    0.001    0.001  213.459  213.459 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:491(find_additional_signals)
       18    0.002    0.000  176.941    9.830 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:362(_top_peaks)
       90    0.004    0.000   52.416    0.582 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:408(_refine)
        1    0.008    0.008   49.577   49.577 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:123(fit_transit)
    53507    1.419    0.000   48.031    0.001 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:175(log_prob)
    53492    7.252    0.000   46.118    0.001 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:166(model)
        1    0.001    0.001   45.128   45.128 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:426(run_mcmc)
     1501    0.095    0.000   45.127    0.030 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:258(sample)
     1500    0.255    0.000   44.875    0.030 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\moves\red_blue.py:52(propose)
     3001    0.252    0.000   44.311    0.015 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:458(compute_log_prob)
    48032    0.143    0.000   43.947    0.001 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:638(__call__)
```

## Hız: son (Kepler-8, 2026-12-05 02:43)

- İndirme/arama süresi: 7.2 s
- Analiz süresi (normal mod, TPF yok): 132.0 s
- Sonuç: detected=True, period_days=3.5225

cProfile (analiz, kümülatif ilk 15):

```
11013527 function calls (10771442 primitive calls) in 131.967 seconds

   Ordered by: cumulative time
   List reduced from 3186 to 15 due to restriction <15>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
      792    0.002    0.000  205.463    0.259 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\concurrent\futures\_base.py:632(result_iterator)
      684    0.004    0.000  205.456    0.300 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\concurrent\futures\_base.py:309(_result_or_cancel)
      684    0.008    0.000  205.441    0.300 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\concurrent\futures\_base.py:424(result)
  323/320    0.008    0.000  205.422    0.642 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\threading.py:337(wait)
      2/1    0.003    0.002  129.754  129.754 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:769(analyze_segments)
      4/3    0.016    0.004   71.971   23.990 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:477(search_transit)
  109/108    0.022    0.000   71.163    0.659 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:391(_bls_power)
        1    0.003    0.003   65.738   65.738 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:540(find_additional_signals)
    19/18    0.003    0.000   57.391    3.188 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:412(_top_peaks)
        1    0.009    0.009   53.453   53.453 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:125(fit_transit)
    53507    1.676    0.000   51.752    0.001 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:177(log_prob)
    53492    7.772    0.000   49.557    0.001 C:\Users\bugra\Desktop\Tum Projeler\AstrAI\transit_analyzer.py:168(model)
        1    0.001    0.001   46.513   46.513 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:426(run_mcmc)
     1501    0.098    0.000   46.512    0.031 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\ensemble.py:258(sample)
     1500    0.254    0.000   46.256    0.031 C:\Users\bugra\AppData\Local\Programs\Python\Python314\Lib\site-packages\emcee\moves\red_blue.py:52(propose)
```
