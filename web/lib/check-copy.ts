// Copy for the vetting checks and the one-sentence verdict. Kept apart from the UI dictionaries
// because the project owner reviews every sentence. The sentences are objective statements: what
// each check measures, the threshold, and what the rule does with the result.
// Rules: one sentence each, plain and modest, no emoji, no em dash, no claim of confirmation.

import type { Lang } from "./i18n";
import type { CheckCode } from "./types";

/** Display order follows vetting.vetting_checks. */
export const CHECK_CODES: readonly CheckCode[] = [
  "known_match",
  "odd_even",
  "half_period",
  "secondary",
  "centroid",
  "radius",
  "kepler_year",
  "a_rs",
  "snr",
  "ml_prob",
];

export interface CheckText {
  name: string;
  /** One sentence: what the check measures and what the rule does with it. */
  why: string;
}

export const CHECK_COPY: Record<CheckCode, Record<Lang, CheckText>> = {
  known_match: {
    en: {
      name: "Catalogue match",
      why: "Compares the detected period with the periods of planets catalogued for this star (NASA Exoplanet Archive); a match within 0.5% marks the signal as a known planet.",
    },
    tr: {
      name: "Katalog eşleşmesi",
      why: "Bulunan periyodu bu yıldız için kataloglanmış gezegenlerin periyotlarıyla (NASA Exoplanet Archive) karşılaştırır; %0.5 içinde eşleşme sinyali bilinen gezegen olarak işaretler.",
    },
  },
  odd_even: {
    en: {
      name: "Odd/even depth",
      why: "Compares the mean depths of odd- and even-numbered transits; a difference of 3σ or more is the rule's criterion for an eclipsing binary at twice the period.",
    },
    tr: {
      name: "Tek-çift derinlik",
      why: "Tek ve çift numaralı geçişlerin ortalama derinliklerini karşılaştırır; 3σ veya üzeri fark, kuralda periyodun iki katında bir örten çift ölçütüdür.",
    },
  },
  half_period: {
    en: {
      name: "Half-period alias",
      why: "Checks whether the signal appears in only half of the transit windows; if so, the true period may be twice as long and the status is limited to Candidate.",
    },
    tr: {
      name: "Yarım periyot",
      why: "Sinyalin geçiş pencerelerinin yalnızca yarısında görünüp görünmediğini denetler; öyleyse gerçek periyot iki kat olabilir ve statü Aday ile sınırlanır.",
    },
  },
  secondary: {
    en: {
      name: "Secondary eclipse",
      why: "Searches for an eclipse at phase 0.5; one of 3σ or more and deeper than 10% of the transit depth is the rule's criterion for a self-luminous companion.",
    },
    tr: {
      name: "İkincil tutulma",
      why: "Faz 0.5'te ikincil tutulma arar; 3σ veya üzeri ve geçiş derinliğinin %10'undan derin bir tutulma, kuralda ışık yayan bir yoldaş ölçütüdür.",
    },
  },
  centroid: {
    en: {
      name: "Centroid offset",
      why: "Measures where on the detector the dimming occurs (difference image, or centroid shift during transit); an offset beyond the limit is the rule's criterion for a signal from a nearby star.",
    },
    tr: {
      name: "Centroid ofseti",
      why: "Sönükleşmenin dedektörde nerede olduğunu ölçer (fark görüntüsü ya da geçiş sırasında ışık merkezi kayması); sınırı aşan ofset, kuralda komşu bir yıldızdan gelen sinyal ölçütüdür.",
    },
  },
  radius: {
    en: {
      name: "Planet radius",
      why: "Compares the estimated radius with 25 R⊕ (about 2.2 Jupiter radii); larger values are the rule's criterion for a stellar-size companion.",
    },
    tr: {
      name: "Gezegen yarıçapı",
      why: "Tahmin edilen yarıçapı 25 R⊕ (yaklaşık 2.2 Jüpiter yarıçapı) ile karşılaştırır; daha büyük değerler kuralda yıldız boyutunda bir yoldaş ölçütüdür.",
    },
  },
  kepler_year: {
    en: {
      name: "Kepler orbital year",
      why: "Flags periods between 330 and 400 days, around Kepler's 372.5-day orbit, where instrumental systematics repeat.",
    },
    tr: {
      name: "Kepler yörünge yılı",
      why: "Kepler'in 372.5 günlük yörüngesi çevresinde, 330 ile 400 gün arasındaki periyotları işaretler; bu aralıkta aletsel sistematikler tekrarlar.",
    },
  },
  a_rs: {
    en: {
      name: "Orbit scale a/R*",
      why: "Compares the fitted a/R* with 1.5; smaller values place the orbit near the stellar surface and are the rule's criterion for a contact binary.",
    },
    tr: {
      name: "Yörünge ölçeği a/R*",
      why: "Uydurulan a/R* değerini 1.5 ile karşılaştırır; daha küçük değerler yörüngeyi yıldız yüzeyine yaklaştırır ve kuralda temas eden çift yıldız ölçütüdür.",
    },
  },
  snr: {
    en: {
      name: "Signal-to-noise",
      why: "Compares the transit signal-to-noise ratio with 10; below it the status is limited to Candidate.",
    },
    tr: {
      name: "Sinyal-gürültü oranı",
      why: "Geçişin sinyal-gürültü oranını 10 ile karşılaştırır; altında statü Aday ile sınırlanır.",
    },
  },
  ml_prob: {
    en: {
      name: "Classifier probability",
      why: "Reports the XGBoost classifier's planet probability; below 50% the status is limited to Candidate, and the classifier cannot set any other status.",
    },
    tr: {
      name: "Sınıflandırıcı olasılığı",
      why: "XGBoost sınıflandırıcısının gezegen olasılığını bildirir; %50'nin altında statü Aday ile sınırlanır, sınıflandırıcı başka bir statü belirleyemez.",
    },
  },
};

/** Qualifiers for a passed secondary-eclipse value (check-format secondaryNote). {pct} is the depth limit. */
export const SECONDARY_NOTE: Record<Lang, { shallow: string; noDip: string }> = {
  en: {
    shallow: "Significant, but shallower than {pct}% of the transit depth",
    noDip: "No dip at phase 0.5",
  },
  tr: {
    shallow: "Anlamlı, ancak geçiş derinliğinin %{pct}'undan sığ",
    noDip: "Faz 0.5'te düşüş yok",
  },
};

/** Name of the centroid check when the pipeline measured an in-transit shift (no difference image). */
export const CENTROID_SHIFT_NAME: Record<Lang, string> = {
  en: "Centroid shift",
  tr: "Centroid kayması",
};

/**
 * One-sentence verdicts. Placeholders: {planet}, {value} (formatted with unit), {limit}, {check}, {status}.
 * Keys: a status for statuses that need no determining check, a check code (or centroid_shift)
 * for the check that set the status, "untested" and the "generic" fallback.
 */
export const VERDICT_COPY: Record<Lang, Record<string, string>> = {
  en: {
    known_planet: "The period matches the catalogued planet {planet} within 0.5%.",
    strong_candidate: "No check failed or went untested.",
    no_signal: "No periodic transit was found above the detection threshold (SNR ≥ 7.1).",
    odd_even: "Odd and even transit depths differ at {value}; the limit for this check is {limit}.",
    secondary: "An eclipse at phase 0.5 was measured at {value}, deeper than 10% of the transit depth; the limits for this check are 3σ and 10%.",
    centroid: "In the difference image the dimming is centred {value} from the target star; the limit for this check is {limit}.",
    centroid_shift: "The light centroid shifts {value} during transit; the limit for this check is {limit}.",
    radius: "The estimated planet radius is {value}; the limit for this check is {limit} R⊕.",
    kepler_year: "The period is {value}, inside the 330–400 d band around Kepler's 372.5-day orbit.",
    a_rs: "The fitted a/R* is {value}; the lower limit for this check is {limit}.",
    half_period: "The signal appears in only half of the transit windows; this check limits the status to Candidate.",
    snr: "The signal-to-noise ratio is {value}, below the {limit} limit; this check limits the status to Candidate.",
    ml_prob: "No false-positive check failed; the classifier's planet probability is {value}, below the {limit} limit, which limits the status to Candidate.",
    untested: "The {check} check could not be run; this limits the status to Candidate.",
    generic: "The rule-based checks set the status to {status}.",
  },
  tr: {
    known_planet: "Periyot, kataloglanmış {planet} gezegeninin periyoduyla %0.5 içinde eşleşiyor.",
    strong_candidate: "Başarısız olan ya da test edilemeyen hiçbir test yok.",
    no_signal: "Tespit eşiğinin (SNR ≥ 7.1) üzerinde periyodik bir geçiş bulunamadı.",
    odd_even: "Tek ve çift geçiş derinlikleri {value} düzeyinde farklı; bu testin sınırı {limit}.",
    secondary: "Faz 0.5'te {value} düzeyinde, geçiş derinliğinin %10'undan derin bir tutulma ölçüldü; bu testin sınırları 3σ ve %10.",
    centroid: "Fark görüntüsünde sönükleşmenin merkezi hedef yıldızdan {value} uzakta; bu testin sınırı {limit}.",
    centroid_shift: "Işık merkezi geçiş sırasında {value} kayıyor; bu testin sınırı {limit}.",
    radius: "Tahmin edilen gezegen yarıçapı {value}; bu testin sınırı {limit} R⊕.",
    kepler_year: "Periyot {value}; bu, Kepler'in 372.5 günlük yörüngesi çevresindeki 330–400 günlük aralığın içinde.",
    a_rs: "Uydurulan a/R* {value}; bu testin alt sınırı {limit}.",
    half_period: "Sinyal geçiş pencerelerinin yalnızca yarısında görülüyor; bu test statüyü Aday ile sınırlıyor.",
    snr: "Sinyal-gürültü oranı {value}, {limit} sınırının altında; bu test statüyü Aday ile sınırlıyor.",
    ml_prob: "Hiçbir sahte pozitif testi başarısız olmadı; sınıflandırıcının gezegen olasılığı {value}, {limit} sınırının altında ve bu, statüyü Aday ile sınırlıyor.",
    untested: "{check} testi çalıştırılamadı; bu, statüyü Aday ile sınırlıyor.",
    generic: "Kural tabanlı testler statüyü {status} olarak belirledi.",
  },
};
