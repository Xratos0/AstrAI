"""Fizik sabitleri (tek yer). Her katsayının kaynağı yanında."""

# Kopparapu et al. 2014, ApJL 787 L29 (arXiv:1404.5292), Tablo 1, 1 M⊕ sütunu.
# S_eff = S☉ + a·T + b·T² + c·T³ + d·T⁴, T = Teff − 5780 K.
# Doğrulama (2026-12-19): arXiv PDF'inden çıkarılan Tablo 1 ile dört sınırın
# 20 katsayısı tek tek karşılaştırıldı; fark yok. Denklem (4) ve T = Teff − 5780 K
# ile geçerlilik aralığı (2600–7200 K) makale metninden teyit edildi.
KOPPARAPU_2014 = {
    "recent_venus": (1.776, 2.136e-4, 2.533e-8, -1.332e-11, -3.097e-15),
    "runaway_greenhouse": (1.107, 1.332e-4, 1.580e-8, -8.308e-12, -1.931e-15),
    "maximum_greenhouse": (0.356, 6.171e-5, 1.698e-9, -3.198e-12, -5.575e-16),
    "early_mars": (0.320, 5.547e-5, 1.526e-9, -2.874e-12, -5.011e-16),
}
KOPPARAPU_T_REF = 5780.0  # K, Kopparapu 2014 Denklem 4
TEFF_RANGE = (2600.0, 7200.0)  # K, Kopparapu 2014 geçerlilik aralığı

R_SUN_AU = 0.00465047  # Güneş yarıçapı, AU
TEFF_SUN = 5772.0  # K, IAU 2015 B3 nominal
RADIUS_ROCKY_ONLY = 1.6  # R⊕, Rogers 2015 / Chen & Kipping kayalık-gazlı geçişi
RADIUS_SUBNEPTUNE_MAX = 2.5  # R⊕, alt-Neptün üst sınırı
MASS_ROCKY_ONLY = 3.0  # M⊕, HWC muhafazakâr kütle eşiği
