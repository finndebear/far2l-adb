#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
#import <objc/runtime.h>

#include <wx/string.h>
#include "printing.h"

// ------------------- Helper functions -------------------

static NSString* ToNSString(const wxString& s) 
{ 
	return [NSString stringWithUTF8String:s.utf8_str().data()]; 
}

static inline NSURL* ToFileURL(const wxString& s) 
{
	return [NSURL fileURLWithPath:ToNSString(s)]; 
}

using PrintPath = const wxString&;
#include "../../MacPrinting.hpp"

void MacNativePrintText(const wxString& text)
{
	@autoreleasepool {
		NSPrintOperation* op = [NSPrintOperation printOperationWithView:CreateTextView(ToNSString(text))];
		[op runOperation];
	}
}

void MacNativePrintHtml(const wxString& html)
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

void MacNativePrintTextFile(const wxString& path)
{
	@autoreleasepool {
		NSString* text = LoadTextFileOrShowError(path);
		if (!text) return;
		NSPrintOperation* op = [NSPrintOperation printOperationWithView:CreateTextView(text)];
		[op runOperation];
	}
}

void MacNativePrintHtmlFile(const wxString& path)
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

void MacNativeShowPageSetupDialog()
{
	@autoreleasepool {
		NSPrintInfo* printInfo = [NSPrintInfo sharedPrintInfo];
		NSPageLayout* pageLayout = [NSPageLayout pageLayout];
		NSInteger result = [pageLayout runModalWithPrintInfo:printInfo];
		(void)result; // retain original behavior; user settings updated in printInfo
	}
}

void MacNativeShowPrintDialog(NSView* viewToPrint)
{
	@autoreleasepool {
		NSPrintInfo* printInfo = [NSPrintInfo sharedPrintInfo];
		NSPrintOperation* op = [NSPrintOperation printOperationWithView:viewToPrint printInfo:printInfo];
		RunPrintOperation(op);
	}
}

// ------------------- Print preview -------------------

void MacNativePrintPreviewText(const wxString& text)
{
	@autoreleasepool {
		MacNativeShowPrintDialog(CreateTextView(ToNSString(text)));
	}
}

void MacNativePrintPreviewHtml(const wxString& html)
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

void MacNativePrintPreviewTextFile(const wxString& path)
{
	@autoreleasepool {
		NSString* text = LoadTextFileOrShowError(path);
		if (!text) return;
		MacNativeShowPrintDialog(CreateTextView(text));
	}
}

void MacNativePrintPreviewHtmlFile(const wxString& path)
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
