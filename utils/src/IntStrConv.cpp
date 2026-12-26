#include <algorithm>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>
#include "utils.h"

extern "C"
{
char *itoa(int i, char *a, int radix)
{
	switch (radix) {
		case 10: sprintf(a, "%d", i); break;
		case 16: sprintf(a, "%x", i); break;
	}
	return a;
}

int _wtoi(const wchar_t *w)
{
	wchar_t *endptr = 0;
	return wcstol(w, &endptr, 10);
}

int64_t _wtoi64(const wchar_t *w)
{
	wchar_t *endptr = 0;
	return wcstoll(w, &endptr, 10);
}

char * _i64toa(int64_t i, char *a, int radix)
{
	switch (radix) {
		case 10: sprintf(a, "%lld", (long long)i); break;
		case 16: sprintf(a, "%llx", (long long)i); break;
	}
	return a;
}

wchar_t * _i64tow(int64_t i, wchar_t *w, int radix)
{
	if (radix < 2 || radix > 36) {
		*w = 0;
		return w;
	}
	wchar_t *digits = w;
	uint64_t magnitude = static_cast<uint64_t>(i);
	if (i < 0) {
		*digits++ = L'-';
		magnitude = 0 - magnitude;
	}
	wchar_t *end = digits;
	do {
		*end++ = L"0123456789abcdefghijklmnopqrstuvwxyz"[magnitude % radix];
		magnitude /= radix;
	} while (magnitude);
	*end = 0;
	std::reverse(digits, end);
	return w;
}

wchar_t * _itow(int i, wchar_t *w, int radix)
{
	return _i64tow(i, w, radix);
}

}

unsigned long long HexToULongLong(const char *str, size_t maxlen, size_t *pos)
{
	unsigned long long out = 0;
	size_t i;
	for (i = pos ? *pos : 0; i < maxlen; ++i) {
		unsigned char x = ParseHexDigit(str[i]);
		if (x == 0xff) {
			break;
		}
		out<<= 4;
		out|= (unsigned long)x;
	}
	if (pos) {
		*pos = i;
	}

	return out;
}

unsigned long long DecToULongLong(const char *str, size_t maxlen, size_t *pos)
{
	unsigned long long out = 0;
	size_t i;
	for (i = pos ? *pos : 0; i < maxlen; ++i) {
		const auto ch = str[i];
		if (ch < '0' || ch > '9') {
			break;
		}
		out*= 10;
		out+= ch - '0';
	}
	if (pos) {
		*pos = i;
	}
	return out;
}

long long DecToLongLong(const char *str, size_t maxlen, size_t *pos)
{
	size_t i = pos ? *pos : 0;
	const bool minus = i < maxlen && str[i] == '-';
	if (minus) ++i;
	const auto value = DecToULongLong(str, maxlen, &i);
	if (pos) *pos = i;
	return static_cast<long long>(minus ? 0ULL - value : value);
}

NumberKind ClassifyNumberStr(const char *str)
{
	if (!*str) {
		return NK_NOT_NUMBER;
	}
	NumberKind out = NK_NUMBER_DEC;

	for (;*str; ++str) {
		if (*str < '0' || *str > '9') {
			if ((*str < 'a' || *str > 'f') && (*str < 'A' || *str > 'F')) {
				return NK_NOT_NUMBER;
			}
			out = NK_NUMBER_HEXDEC;
		}
	}

	return out;
}

char MakeHexDigit(const unsigned char c)
{
	if (c <= 9) {
		return '0' + c;
	}

	if (c <= 0xf) {
		return 'a' + (c - 0xa);
	}

	return 0;
}


static void AppendHex(std::string &s, uint64_t v)
{
	if (v == 0) {
		s+= '0';
		return;
	}

	const size_t prev_sz = s.size();
	size_t i = 0;
	for (uint64_t tmp = v; tmp; tmp/= 16) {
		++i;
	}
	s.resize(prev_sz + i);
	for (uint64_t tmp = v; tmp; tmp/= 16) {
		--i;
		s[prev_sz + i] = MakeHexDigit((unsigned char)(tmp % 16));
	}
}

std::string ToHex(uint64_t v)
{
	std::string s;
	AppendHex(s, v);
	return s;
}

std::string ToPrefixedHex(uint64_t v, const char *prefix)
{
	std::string s(prefix);
	AppendHex(s, v);
	return s;
}
