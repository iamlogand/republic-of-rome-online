export const STATESMAN_NAMES: Record<string, string> = {
  "1a": "P. Cornelius Scipio Africanus",
  "2a": "Q. Fabius Maximus Verrucosus Cunctator",
  "18a": "T. Quinctius Flamininus",
  "19a": "L. Aemilius Paullus Macedonicus",
  "22a": "M. Porcius Cato the Elder",
  "1b": "P. Cornelius Scipio Aemilianus Africanus",
  "1c": "L. Cornelius Sulla",
  "7a": "M. Fulvius Flaccus",
  "21a": "C. Servilius Glaucia",
  "23a": "P. Popillius Laenas",
  "25a": "T. Sempronius Gracchus",
  "25b": "C. Sempronius Gracchus",
  "27a": "C. Marius",
  "4a": "C. Julius Caesar",
  "22b": "M. Porcius Cato the Younger",
  "28a": "M. Tullius Cicero",
  "29a": "M. Licinius Crassus",
  "29b": "L. Licinius Lucullus",
  "30a": "Cn. Pompeius Magnus",
}

export const STATESMAN_ABILITIES: Record<string, string> = {
  "1a": "Punic War specialist",
  "2a": "Halves all combat losses",
  "18a": "Macedonian War specialist",
  "19a": "Macedonian War specialist",
  "22a": "1 free tribune per turn",
}

// Opponents by statesman code, as shown with a "-" on the card (§1.07.411)
export const STATESMAN_OPPONENTS: Record<string, Record<string, string>> = {
  "1a": { "22a": "Cato the Elder" },
  "18a": { "22a": "Cato the Elder" },
  "22a": { "1a": "Scipio Africanus", "18a": "Flamininus" },
}

export const SERIES_NULLIFIERS: Record<string, string> = {
  "1a": "Punic",
  "18a": "Macedonian",
  "19a": "Macedonian",
}
