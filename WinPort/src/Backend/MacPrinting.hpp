static void ShowFileLoadError(PrintPath path, NSError *err = nil)
{
	NSAlert* alert = [[NSAlert alloc] init];
	alert.messageText = @"Failed to load file for printing";
	NSString *info = err ? err.localizedDescription : @"Unknown error";
	alert.informativeText = [NSString stringWithFormat:@"%@\n%@", info, ToNSString(path)];
	[alert runModal];
}

static NSString* LoadTextFileOrShowError(PrintPath path)
{
	NSError* err = nil;
	NSString* contents =
		[NSString stringWithContentsOfFile:ToNSString(path)
								  encoding:NSUTF8StringEncoding
									 error:&err];
	if (!contents)
		ShowFileLoadError(path, err);
	return contents;
}

static bool LoadHtmlStringFromFile(PrintPath path, NSString **htmlOut, NSURL **baseURLOut)
{
	NSURL* url = ToFileURL(path);
	NSError* err = nil;
	NSString* html = [NSString stringWithContentsOfURL:url
											   encoding:NSUTF8StringEncoding
												  error:&err];
	if (!html)
	{
		ShowFileLoadError(path, err);
		return false;
	}

	if (htmlOut)
		*htmlOut = html;
	if (baseURLOut)
		*baseURLOut = [url URLByDeletingLastPathComponent];
	return true;
}

static NSTextView* CreateTextView(NSString* text)
{
	NSTextView* view = [[NSTextView alloc] initWithFrame:NSMakeRect(0,0,600,800)];
	view.string = text;
	view.font = [NSFont fontWithName:@"Menlo" size:10];
	view.verticallyResizable = YES;
	view.horizontallyResizable = NO;
	return view;
}

static void RunPrintOperation(NSPrintOperation* op)
{
	NSWindow* parentWindow = [NSApp keyWindow] ?: [NSApp mainWindow];
	if (parentWindow) {
		[op runOperationModalForWindow:parentWindow delegate:nil didRunSelector:NULL contextInfo:NULL];
	} else {
		[op runOperation];
	}
}

// ------------------- WebView printing helper -------------------

@interface WebViewPrintHelper : NSObject <WKNavigationDelegate>
@property (nonatomic, strong) WKWebView *webView;
@property (nonatomic, copy) void (^completion)(WKWebView *);
@end

static char kWebViewPrintHelperKey;

@implementation WebViewPrintHelper
- (void)finishWithWebView:(WKWebView*)webView
{
	if (!self.completion) return;
	void (^block)(WKWebView*) = self.completion;
	self.completion = nil;

	webView.navigationDelegate = nil;
	objc_setAssociatedObject(webView, &kWebViewPrintHelperKey, nil, OBJC_ASSOCIATION_ASSIGN);
	self.webView = nil;

	block(webView);
}

- (void)webView:(WKWebView*)webView didFinishNavigation:(WKNavigation *)navigation { [self finishWithWebView:webView]; }
- (void)webView:(WKWebView*)webView didFailNavigation:(WKNavigation *)navigation withError:(NSError *)error { [self finishWithWebView:webView]; }
- (void)webView:(WKWebView*)webView didFailProvisionalNavigation:(WKNavigation *)navigation withError:(NSError *)error { [self finishWithWebView:webView]; }
@end

static void RunWebViewPrintOperationWhenReady(WKWebView *webView, void (^operation)(WKWebView *))
{
	if (!webView.isLoading) {
		operation(webView);
		return;
	}

	WebViewPrintHelper *helper = [[WebViewPrintHelper alloc] init];
	helper.webView = webView;
	helper.completion = operation;
	webView.navigationDelegate = helper;
	objc_setAssociatedObject(webView, &kWebViewPrintHelperKey, helper, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
}

// ------------------- Public API functions -------------------
