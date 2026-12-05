// English UI copy. Structure is grouped by area; tr.ts must mirror every key (lib/i18n.test.ts).
// Placeholders in {braces} are filled by the component.

export const en = {
  common: {
    recordedDemo: "Recorded demo",
    recordedDemoHint: "Results come from analyses recorded earlier, not from a live run.",
    notMeasured: "Not measured",
    notTested: "Not tested",
    notApplicable: "Not applicable",
    skipToContent: "Skip to content",
  },
  nav: {
    label: "Main",
    home: "AstrAI home",
    analysis: "Analysis",
    benchmark: "Benchmark",
    howItWorks: "How it works",
  },
  settings: {
    language: "Language",
    theme: "Theme",
    themeLight: "Light",
    themeDark: "Dark",
    themeSystem: "System",
  },
  lang: {
    en: "English",
    tr: "Türkçe",
  },
  apiUnavailable: {
    title: "Python API is not running",
    body: "Start it with {command} in {dir}.",
    retry: "Reload this page once it is running.",
  },
  status: {
    no_signal: "No significant signal",
    false_positive: "False positive",
    fp_suspect: "Suspected false positive",
    candidate: "Candidate",
    strong_candidate: "Strong candidate",
    known_planet: "Known planet",
    error: "Error",
  },
  check: {
    result: {
      pass: "Passed",
      fail: "Failed",
      untested: "Not tested",
      not_applicable: "Not applicable",
    },
  },
  analysis: {
    notFound: "There is no recorded analysis for this target.",
  },
};

export type Dict = typeof en;
