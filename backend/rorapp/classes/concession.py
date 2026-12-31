from enum import Enum


class Concession(Enum):
    ARMAMENTS = "armaments"
    SHIP_BUILDING = "ship building"
    AEGYPTIAN_GRAIN = "Aegyptian grain"
    SICILIAN_GRAIN = "Sicilian grain"
    HARBOR_FEES = "harbor fees"
    MINING = "mining"
    LATIUM_TAX_FARMER = "Latium tax farmer"
    ETRURIA_TAX_FARMER = "Etruria tax farmer"
    SAMNIUM_TAX_FARMER = "Samnium tax farmer"
    CAMPANIA_TAX_FARMER = "Campania tax farmer"
    APULIA_TAX_FARMER = "Apulia tax farmer"
    LUCANIA_TAX_FARMER = "Lucania tax farmer"
    LAND_COMMISSIONER = "land commissioner"

    @property
    def display_name(self) -> str:
        return self.value.title()


GRAIN_CONCESSION_REVENUE = {
    Concession.AEGYPTIAN_GRAIN: 5,
    Concession.SICILIAN_GRAIN: 4,
}
