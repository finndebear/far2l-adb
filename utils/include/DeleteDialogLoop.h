#pragma once

// A worker can finish while either the progress window or confirmation is open.
template<class State, class Show, class Confirm>
void RunDeleteDialog(State &state, bool &closed, Show show, Confirm confirm)
{
	while (!state.finished && !state.IsAborting()) {
		closed = false;
		show();
		if (closed || state.finished || state.IsAborting()) break;
		if (confirm() && !state.finished) {
			state.SetAborting();
			break;
		}
	}
}

template<class State, class Confirm, class Update, class Close>
bool HandleDeleteDialogEvent(State &state, bool &closed, bool idle, bool escape,
		Confirm confirm, Update update, Close close)
{
	if (idle && !state.finished) update();
	if (escape && !state.finished && confirm() && !state.finished) state.SetAborting();
	if ((idle || escape) && (state.finished || state.IsAborting()) && !closed) {
		closed = true;
		close();
	}
	return escape;
}
