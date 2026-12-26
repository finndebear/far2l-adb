#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
#import <objc/runtime.h>

#include "printing.h"
#include "WideMB.h"

static NSString* ToNSString(const wchar_t* s)
{
	if (!s) {
		return @"";
	}
	const std::string mb = Wide2MB(s);
	return [NSString stringWithUTF8String:mb.c_str()];
}

static inline NSURL* ToFileURL(const wchar_t* s)
{
	return [NSURL fileURLWithPath:ToNSString(s)];
}

using PrintPath = const wchar_t*;
#include "../../MacPrinting.hpp"

void MacNativePrintTextW(const wchar_t* text)
{
	@autoreleasepool {
		NSPrintOperation* op = [NSPrintOperation printOperationWithView:CreateTextView(ToNSString(text))];
		[op runOperation];
	}
}

void MacNativePrintHtmlW(const wchar_t* html)
{
	@autoreleasepool {
		WKWebView* web = [[WKWebView alloc] initWithFrame:NSMakeRect(0,0,600,800)];
		[web loadHTMLString:ToNSString(html) baseURL:nil];

		RunWebViewPrintOperationWhenReady(web, ^(WKWebView* readyWeb){
			NSPrintOperation* op = [readyWeb printOperationWithPrintInfo:[NSPrintInfo sharedPrintInfo]];
			[op runOperation];
		});
	}
}

void MacNativePrintTextFileW(const wchar_t* path)
{
	@autoreleasepool {
		NSString* text = LoadTextFileOrShowError(path);
		if (!text) return;
		NSPrintOperation* op = [NSPrintOperation printOperationWithView:CreateTextView(text)];
		[op runOperation];
	}
}

void MacNativePrintHtmlFileW(const wchar_t* path)
{
	@autoreleasepool {
		NSString *html = nil;
		NSURL *baseURL = nil;
		if (!LoadHtmlStringFromFile(path, &html, &baseURL)) return;

		WKWebView* web = [[WKWebView alloc] initWithFrame:NSMakeRect(0,0,600,800)];
		[web loadHTMLString:html baseURL:baseURL];

		RunWebViewPrintOperationWhenReady(web, ^(WKWebView* readyWeb){
			NSPrintOperation* op = [readyWeb printOperationWithPrintInfo:[NSPrintInfo sharedPrintInfo]];
			[op runOperation];
		});
	}
}

void MacNativeShowPageSetupDialogW()
{
	@autoreleasepool {
		NSPrintInfo* printInfo = [NSPrintInfo sharedPrintInfo];
		NSPageLayout* pageLayout = [NSPageLayout pageLayout];
		NSInteger result = [pageLayout runModalWithPrintInfo:printInfo];
		(void)result;
	}
}

static void MacNativeShowPrintDialog(NSView* viewToPrint)
{
	@autoreleasepool {
		NSPrintInfo* printInfo = [NSPrintInfo sharedPrintInfo];
		NSPrintOperation* op = [NSPrintOperation printOperationWithView:viewToPrint printInfo:printInfo];
		RunPrintOperation(op);
	}
}

void MacNativePrintPreviewTextW(const wchar_t* text)
{
	@autoreleasepool {
		MacNativeShowPrintDialog(CreateTextView(ToNSString(text)));
	}
}

void MacNativePrintPreviewHtmlW(const wchar_t* html)
{
	@autoreleasepool {
		WKWebView* web = [[WKWebView alloc] initWithFrame:NSMakeRect(0,0,600,800)];
		[web loadHTMLString:ToNSString(html) baseURL:nil];

		RunWebViewPrintOperationWhenReady(web, ^(WKWebView* readyWeb){
			NSPrintOperation* op = [readyWeb printOperationWithPrintInfo:[NSPrintInfo sharedPrintInfo]];
			RunPrintOperation(op);
		});
	}
}

void MacNativePrintPreviewTextFileW(const wchar_t* path)
{
	@autoreleasepool {
		NSString* text = LoadTextFileOrShowError(path);
		if (!text) return;
		MacNativeShowPrintDialog(CreateTextView(text));
	}
}

void MacNativePrintPreviewHtmlFileW(const wchar_t* path)
{
	@autoreleasepool {
		NSString *html = nil;
		NSURL *baseURL = nil;
		if (!LoadHtmlStringFromFile(path, &html, &baseURL)) return;

		WKWebView* web = [[WKWebView alloc] initWithFrame:NSMakeRect(0,0,600,800)];
		[web loadHTMLString:html baseURL:baseURL];

		RunWebViewPrintOperationWhenReady(web, ^(WKWebView* readyWeb){
			NSPrintOperation* op = [readyWeb printOperationWithPrintInfo:[NSPrintInfo sharedPrintInfo]];
			RunPrintOperation(op);
		});
	}
}
