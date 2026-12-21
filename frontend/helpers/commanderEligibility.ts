import Senator from "@/classes/Senator"

/**
 * Returns the list of senators eligible to command a military force deployment,
 * accounting for Dictator + Master of Horse pairing and Field Consul ordering.
 */
export function getEligibleCommanders(senators: Senator[]): Senator[] {
  const mohExists = senators.some((s) => s.titles.includes("Master of Horse"))
  let commanders = senators
    .filter(
      (s) =>
        s.alive &&
        s.faction !== null &&
        s.location === "Rome" &&
        (s.titles.includes("Rome Consul") ||
          s.titles.includes("Field Consul") ||
          (s.titles.includes("Dictator") && mohExists)),
    )
    .sort((a, b) => a.familyName.localeCompare(b.familyName))

  // Field Consul ordering restriction (consuls only, Dictator is exempt)
  const fieldConsuls = commanders.filter((s) =>
    s.titles.includes("Field Consul"),
  )
  if (fieldConsuls.length === 1 && fieldConsuls[0].location === "Rome") {
    commanders = commanders.filter((s) => !s.titles.includes("Rome Consul"))
  }

  return commanders
}
