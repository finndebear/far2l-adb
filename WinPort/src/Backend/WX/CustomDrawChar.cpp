#include "../BoxCharGeometry.hpp"
#include "CustomDrawChar.h"

namespace WXCustomDrawChar
{

	DrawT Get(const wchar_t c)
	{
		return BoxCharGeometry<Painter>::Get(c);
	}
}
