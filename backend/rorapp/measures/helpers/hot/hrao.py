from rorapp.helpers.hot.hrao import assign_hrao_titles


def recompute_hrao(state, *, transfer_presiding_magistrate: bool = False) -> None:
    message = assign_hrao_titles(
        state.senators, transfer_presiding_magistrate=transfer_presiding_magistrate
    )
    if message:
        state.log_messages.append(message)
