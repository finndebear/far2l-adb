#pragma once

static int ColorTableIndex(int index, int mode, int key)
{
	const int width = mode < 2 ? 64 : 16;
	const int count = mode < 2 ? 768 : 96;
	switch (key) {
		case KEY_LEFT: case KEY_NUMPAD4: case KEY_MSWHEEL_LEFT: --index; break;
		case KEY_RIGHT: case KEY_NUMPAD6: case KEY_MSWHEEL_RIGHT: ++index; break;
		case KEY_UP: case KEY_NUMPAD8: case KEY_MSWHEEL_UP: case KEY_PGUP: case KEY_NUMPAD9:
			index-= width;
			break;
		case KEY_DOWN: case KEY_NUMPAD2: case KEY_MSWHEEL_DOWN: case KEY_PGDN: case KEY_NUMPAD3:
			index+= width;
			break;
		case KEY_HOME: case KEY_NUMPAD7: return 0;
		case KEY_END: case KEY_NUMPAD1: return count - 1;
		default: return -1;
	}
	return (index + count) % count;
}
