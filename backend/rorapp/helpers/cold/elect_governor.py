from rorapp.models import Province


def clear_governorship(province: Province) -> None:
    province.governor = None
    province.term = None
    province.recently_elected = False
    province.save()
