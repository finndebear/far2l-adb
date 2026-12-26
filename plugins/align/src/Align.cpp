#include <farplug-wide.h>
#include "AlignLng.hpp"
#include "Align.hpp"
#include "AlignMix.icpp"

#include <utils.h>
#include <climits>
#include <string>
#include <vector>
#include <stdexcept>
#include <KeyFileHelper.h>

#define INI_LOCATION InMyConfig("plugins/align/config.ini")
#define INI_SECTION  "Settings"

#ifndef UNICODE
#define GetCheck(i)   DialogItems[i].Selected
#define GetDataPtr(i) DialogItems[i].Data
#else
#define GetCheck(i)   (int)Info.SendDlgMessage(hDlg, DM_GETCHECK, i, 0)
#define GetDataPtr(i) ((const TCHAR *)Info.SendDlgMessage(hDlg, DM_GETCONSTTEXTPTR, i, 0))
#endif

static void ReformatBlock(int RightMargin, int SmartMode, int Justify);
static void JustifyBlock(int RightMargin);
using Line = std::basic_string<TCHAR>;

static void JustifyLine(Line& line, int width)
{
	if (line.size() >= size_t(width)) return;
	size_t gaps = 0;
	for (size_t i = 1; i < line.size(); ++i)
		if (line[i-1] != _T(' ') && line[i] == _T(' ')) ++gaps;
	if (!gaps) return;

	size_t spaces = width - line.size();
	Line result;
	result.reserve(width);
	for (size_t i = 0; i < line.size(); ++i) {
		if (i && line[i-1] != _T(' ') && line[i] == _T(' ')) {
			const auto extra = spaces / gaps + (spaces % gaps != 0);
			result.append(extra, _T(' '));
			spaces -= extra;
			--gaps;
		}
		result.push_back(line[i]);
	}
	line.swap(result);
}

SHAREDSYMBOL int WINAPI EXP_NAME(GetMinFarVersion)()
{
	return FARMANAGERVERSION;
}

SHAREDSYMBOL void WINAPI EXP_NAME(SetStartupInfo)(const struct PluginStartupInfo *Info)
{
	::Info = *Info;
	::FSF = *Info->FSF;
	::Info.FSF = &::FSF;
}

SHAREDSYMBOL HANDLE WINAPI EXP_NAME(OpenPlugin)(int OpenFrom, INT_PTR Item)
{
	struct InitDialogItem InitItems[] = {
		{DI_DOUBLEBOX, 3, 1, 72, 8, 0, 0, 0,                            0, (TCHAR *)MAlign      },
		{DI_FIXEDIT,   5, 2, 7,  3, 1, 0, 0,                            0, _T("")               },
		{DI_TEXT,      9, 2, 0,  0, 0, 0, 0,                            0, (TCHAR *)MRightMargin},
		{DI_CHECKBOX,  5, 3, 0,  0, 0, 0, 0,                            0, (TCHAR *)MReformat   },
		{DI_CHECKBOX,  5, 4, 0,  0, 0, 0, 0,                            0, (TCHAR *)MSmartMode  },
		{DI_CHECKBOX,  5, 5, 0,  0, 0, 0, 0,                            0, (TCHAR *)MJustify    },
		{DI_TEXT,      5, 6, 0,  0, 0, 0, DIF_BOXCOLOR | DIF_SEPARATOR, 0, _T("")               },
		{DI_BUTTON,    0, 7, 0,  0, 0, 0, DIF_CENTERGROUP,              1, (TCHAR *)MOk         },
		{DI_BUTTON,    0, 7, 0,  0, 0, 0, DIF_CENTERGROUP,              0, (TCHAR *)MCancel     }
	};

	struct FarDialogItem DialogItems[ARRAYSIZE(InitItems)];
	InitDialogItems(InitItems, DialogItems, ARRAYSIZE(InitItems));
	KeyFileHelper kfh(INI_LOCATION);
	int RightMargin = kfh.GetInt(INI_SECTION, ("RightMargin"), 75);
	int Reformat = kfh.GetInt(INI_SECTION, ("Reformat"), TRUE);
	int SmartMode = kfh.GetInt(INI_SECTION, ("SmartMode"), FALSE);
	int Justify = kfh.GetInt(INI_SECTION, ("Justify"), FALSE);
#ifdef UNICODE
	wchar_t marstr[32];
	DialogItems[1].PtrData = marstr;
	FSF.snprintf(marstr, ARRAYSIZE(marstr), L"%d", RightMargin);
#else
	FSF.snprintf(DialogItems[1].Data, ARRAYSIZE(DialogItems[1].Data), "%d", RightMargin);
#endif
	DialogItems[3].Selected = Reformat;
	DialogItems[4].Selected = SmartMode;
	DialogItems[5].Selected = Justify;
#ifndef UNICODE
	int ExitCode = Info.Dialog(Info.ModuleNumber, -1, -1, 76, 10, NULL, DialogItems, ARRAYSIZE(DialogItems));
#else
	HANDLE hDlg = Info.DialogInit(Info.ModuleNumber, -1, -1, 76, 10, NULL, DialogItems,
			ARRAYSIZE(DialogItems), 0, 0, NULL, 0);
	if (hDlg == INVALID_HANDLE_VALUE)
		return INVALID_HANDLE_VALUE;

	int ExitCode = Info.DialogRun(hDlg);
#endif
	if (ExitCode != 7)
		goto done;
	RightMargin = FSF.atoi(GetDataPtr(1));
	Reformat = GetCheck(3);
	SmartMode = GetCheck(4);
	Justify = GetCheck(5);
	kfh.SetInt(INI_SECTION, ("Reformat"), Reformat);
	kfh.SetInt(INI_SECTION, ("RightMargin"), RightMargin);
	kfh.SetInt(INI_SECTION, ("SmartMode"), SmartMode);
	kfh.SetInt(INI_SECTION, ("Justify"), Justify);
	Info.EditorControl(ECTL_TURNOFFMARKINGBLOCK, NULL);
	if (Reformat)
		ReformatBlock(RightMargin, SmartMode, Justify);
	else if (Justify)
		JustifyBlock(RightMargin);
done:
#ifdef UNICODE
	Info.DialogFree(hDlg);
#endif
	return (INVALID_HANDLE_VALUE);
}

static void ReplaceBlock(const EditorInfo& ei, int count, const std::vector<Line>& lines)
{
	EditorSetPosition pos;
	memset(&pos, -1, sizeof(pos));
	pos.CurLine = ei.BlockStartLine;
	pos.CurPos = 0;
	EditorUndoRedo undo{};
	undo.Command = EUR_BEGIN;
	if (!Info.EditorControl(ECTL_UNDOREDO, &undo)) return;
	bool changed = false;
	bool ok = Info.EditorControl(ECTL_SETPOSITION, &pos);
	while (ok && count != int(lines.size())) {
		const bool insert = count < int(lines.size());
		ok = Info.EditorControl(insert ? ECTL_INSERTSTRING : ECTL_DELETESTRING, nullptr);
		if (ok) {
			changed = true;
			count += insert ? 1 : -1;
		}
	}
	for (int i = 0; ok && i < count; ++i) {
		EditorSetString ess{};
		ess.StringNumber = ei.BlockStartLine + i;
		ess.StringText = lines[i].c_str();
		ess.StringLength = int(lines[i].size());
		ok = Info.EditorControl(ECTL_SETSTRING, &ess);
		changed |= ok;
	}
	undo.Command = EUR_END;
	Info.EditorControl(ECTL_UNDOREDO, &undo);
	if (!ok && changed) {
		undo.Command = EUR_UNDO;
		Info.EditorControl(ECTL_UNDOREDO, &undo);
	}
	pos.CurLine = ei.CurLine;
	pos.CurPos = ei.CurPos;
	Info.EditorControl(ECTL_SETPOSITION, &pos);
}

void ReformatBlock(int RightMargin, int SmartMode, int Justify) try
{
	EditorInfo ei{};
	if (!Info.EditorControl(ECTL_GETINFO, &ei) || ei.BlockType != BTYPE_STREAM ||
			RightMargin < 1 || ei.BlockStartLine < 0 || ei.TabSize < 1) return;

	Line TotalString;
	int count = 0, IndentSize = RightMargin < 1024 ? RightMargin - 1 : 1023;
	for (int index = ei.BlockStartLine; index < ei.TotalLines; ++index) {
		EditorGetString egs{};
		egs.StringNumber = index;
		if (!Info.EditorControl(ECTL_GETSTRING, &egs)) return;
		if (egs.SelStart == -1 || egs.SelStart == egs.SelEnd) break;
		++count;
		Line line;
		for (int i = 0; i < egs.StringLength; ++i) {
			if (egs.StringText[i] == _T('\t'))
				line.append(ei.TabSize - line.size() % ei.TabSize, _T(' '));
			else
				line.push_back(egs.StringText[i]);
		}
		const auto first = line.find_first_not_of(_T(' '));
		if (first == Line::npos) continue;
		if (first < size_t(IndentSize)) IndentSize = int(first);
		if (!TotalString.empty() && TotalString.back() != _T(' ')) TotalString.push_back(_T(' '));
		TotalString.append(line, first, Line::npos);
		if (TotalString.size() > INT_MAX - 32) return;
	}
	if (!count || TotalString.empty()) return;
	TotalString.push_back(_T(' '));
	const int TotalLength = int(TotalString.size());
	std::vector<Line> lines;
	auto emit = [&](int start, int length, bool justify) {
		while (length && TotalString[start + length - 1] == _T(' ')) --length;
		Line line = TotalString.substr(start, length);
		if (justify) JustifyLine(line, RightMargin - IndentSize);
		line.insert(0, IndentSize, _T(' '));
		lines.push_back(std::move(line));
	};

	int LastSplitPos = 0, PrevSpacePos;
	while (LastSplitPos < TotalLength && TotalString[LastSplitPos] == _T(' '))
		LastSplitPos++;
	PrevSpacePos = LastSplitPos;

	for (int I = LastSplitPos; I < TotalLength; I++) {
		int Length = I - LastSplitPos;
		int LastLength = PrevSpacePos - LastSplitPos;
		if (TotalString[I] == _T(' ') && Length > RightMargin - IndentSize
				&& LastLength <= RightMargin - IndentSize) {
			if (LastLength <= 0) {
				PrevSpacePos = I;
				LastLength = Length;
			}

			if (SmartMode) {
				int Space1 = -1, Space2 = -1;
				for (int J = PrevSpacePos - 1; J > LastSplitPos + 20; J--) {
					if (TotalString[J] == _T(' ')) {
						if (Space2 == -1)
							Space2 = J;
						else {
							if (Space1 == -1)
								Space1 = J;
							else
								break;
						}
					}
				}
				if (Space2 != -1 && PrevSpacePos - Space2 < 4)
					if (Space1 == -1 || Space2 - Space1 > 4 || PrevSpacePos - Space2 == 2) {
						PrevSpacePos = Space2;
						while (PrevSpacePos > LastSplitPos + 1 && TotalString[PrevSpacePos - 1] == _T(' '))
							PrevSpacePos--;
						LastLength = PrevSpacePos - LastSplitPos;
					}
			}

			I = PrevSpacePos;

			emit(LastSplitPos, LastLength, Justify);
			while (I < TotalLength && TotalString[I] == _T(' '))
				PrevSpacePos = I++;
			LastSplitPos = I;
		}
		if (I < TotalLength && TotalString[I] == _T(' '))
			PrevSpacePos = I;
	}
	if (LastSplitPos < TotalLength) emit(LastSplitPos, TotalLength - LastSplitPos, false);
	if (lines.size() > size_t(INT_MAX - ei.TotalLines)) return;
	ReplaceBlock(ei, count, lines);
} catch (const std::bad_alloc&) {
	// All input and output buffers are prepared before the undo group starts.
} catch (const std::length_error&) {
}

void JustifyBlock(int RightMargin)
{
	EditorInfo ei;
	Info.EditorControl(ECTL_GETINFO, &ei);

	if (ei.BlockType != BTYPE_STREAM)
		return;

	struct EditorGetString egs;
	egs.StringNumber = ei.BlockStartLine;

	while (1) {
		if (!Info.EditorControl(ECTL_GETSTRING, &egs))
			break;
		if (egs.SelStart == -1 || egs.SelStart == egs.SelEnd)
			break;
		int ExpNum = egs.StringNumber;
		if (!Info.EditorControl(ECTL_EXPANDTABS, &ExpNum))
			break;
		Info.EditorControl(ECTL_GETSTRING, &egs);

		struct EditorSetString ess;
		ess.StringNumber = egs.StringNumber;

		ess.StringText = (TCHAR *)egs.StringText;
		ess.StringEOL = (TCHAR *)egs.StringEOL;
		ess.StringLength = egs.StringLength;

		if (ess.StringLength < RightMargin) {
			try {
				Line line(ess.StringText, ess.StringLength);
				const auto end = line.find_last_not_of(_T(' '));
				if (end != Line::npos) line.resize(end + 1);
				JustifyLine(line, RightMargin);
				if (line.size() == size_t(RightMargin)) {
					ess.StringText = line.c_str();
					ess.StringLength = RightMargin;
					Info.EditorControl(ECTL_SETSTRING, &ess);
				}
			} catch (const std::exception&) {
				return;
			}
		}
		++egs.StringNumber;
	}
}

SHAREDSYMBOL void WINAPI EXP_NAME(GetPluginInfo)(struct PluginInfo *Info)
{
	Info->StructSize = sizeof(*Info);
	Info->SysID = 0xB076F0B0;
	Info->Flags = PF_EDITOR | PF_DISABLEPANELS;
	Info->DiskMenuStringsNumber = 0;
	static const TCHAR *PluginMenuStrings[1];
	PluginMenuStrings[0] = GetMsg(MAlign);
	Info->PluginMenuStrings = PluginMenuStrings;
	Info->PluginMenuStringsNumber = ARRAYSIZE(PluginMenuStrings);
	Info->PluginConfigStringsNumber = 0;
}
