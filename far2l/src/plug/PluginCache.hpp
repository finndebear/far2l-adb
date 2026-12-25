#pragma once

// Accept both the narrow and wide API string types supported by KeyFileHelper.
// A preloaded plugin has no cached menus or callable exports.
template<class Cache, class InfoType>
static bool WritePluginMetadata(Cache &kfh, const char *section, const char *moduleID, const InfoType &Info)
{
	kfh.SetInt(section, szCache_Preopen, ((Info.Flags & PF_PREOPEN) != 0));

	if ((Info.Flags & PF_PRELOAD) != 0) {
		kfh.SetInt(section, szCache_Preload, 1);
		return true;
	}

	kfh.SetString(section, "ID", moduleID);

	for (int i = 0; i < Info.DiskMenuStringsNumber; i++) {
		kfh.SetString(section, StrPrintf(FmtDiskMenuStringD, i), Info.DiskMenuStrings[i]);
	}

	for (int i = 0; i < Info.PluginMenuStringsNumber; i++) {
		kfh.SetString(section, StrPrintf(FmtPluginMenuStringD, i),
				Info.PluginMenuStrings[i]);
	}

	for (int i = 0; i < Info.PluginConfigStringsNumber; i++) {
		kfh.SetString(section, StrPrintf(FmtPluginConfigStringD, i),
				Info.PluginConfigStrings[i]);
	}

	kfh.SetString(section, "CommandPrefix", Info.CommandPrefix);
	kfh.SetUInt(section, "Flags", Info.Flags);

	kfh.SetUInt(section, szCache_SysID, Info.SysID);
	return false;
}
