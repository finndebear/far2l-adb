#include "../BoxCharGeometry.hpp"
#include <algorithm>
#include "SDLBoxChars.h"

namespace SDLBoxChar
{

bool Painter::MayDrawFadedEdges() const
{
	return false;
}

void Painter::SetColorFaded()
{
}

void Painter::SetColorExtraFaded()
{
}

void Painter::FillRectangle(int left, int top, int right, int bottom)
{
	if (!renderer) {
		return;
	}
	if (right < left) std::swap(left, right);
	if (bottom < top) std::swap(top, bottom);
	const int width = right - left + 1;
	const int height = bottom - top + 1;
	if (width <= 0 || height <= 0) {
		return;
	}
	SDL_Rect rect{
		origin_x + left,
		origin_y + top,
		width,
		height
	};
	SDL_SetRenderDrawColor(renderer, color.r, color.g, color.b, color.a);
	SDL_RenderFillRect(renderer, &rect);
}

void Painter::FillPixel(int left, int top)
{
	FillRectangle(left, top, left, top);
}

	DrawT Get(uint32_t c)
	{
		return BoxCharGeometry<Painter>::Get(c);
	}
}
