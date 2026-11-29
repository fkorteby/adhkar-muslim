import 'dart:math';

import 'package:adhkar_flutter/utils/utils.dart';
import 'package:flutter/material.dart';
import 'package:pdfrx/pdfrx.dart';

/*
  * Second page to display the pdf
  *
  * The viewer is pdfrx (PDFium): pages are rendered on background threads, in tiles, with a
  * cache. The Syncfusion viewer of the upgraded app rendered every page as a full bitmap on
  * Android's main thread, which froze scrolling and taps (Choreographer "Skipped 60 frames").
*/

class SecondPage extends StatefulWidget {
  final VoidCallback backPressed;
  final PdfViewerController controller;

  /// Page asked by the index (1 = first page of the PDF). The viewer goes there as soon as the
  /// document is ready, or at once when it already is.
  final ValueNotifier<int?> pageToOpen;

  const SecondPage(
      {super.key,
      required this.backPressed,
      required this.controller,
      required this.pageToOpen});

  @override
  State<SecondPage> createState() => _SecondPageState();
}

class _SecondPageState extends State<SecondPage>
    with AutomaticKeepAliveClientMixin {
  @override
  void initState() {
    super.initState();
    widget.pageToOpen.addListener(_openRequestedPage);
  }

  @override
  void dispose() {
    widget.pageToOpen.removeListener(_openRequestedPage);
    super.dispose();
  }

  void _openRequestedPage() {
    final page = widget.pageToOpen.value;
    final c = widget.controller;
    if (page == null || !c.isReady) return;
    // page width = screen width, top of the page right under the bar (like the old viewer);
    // goToPage(anchor: top) would centre a page that fits on the screen.
    final m = c.calcMatrixFitWidthForPage(pageNumber: page.clamp(1, c.pageCount));
    if (m != null) c.goTo(c.makeMatrixInSafeRange(m), duration: Duration.zero);
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return Scaffold(
      appBar: AppBar(
        backgroundColor: Color(0xff356e6e),
        automaticallyImplyLeading: false,
        centerTitle: true,
        title: Text(
          'الرّجُوع إلَى الفَهرَس',
          textAlign: TextAlign.center,
          style: TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.bold,
          ),
        ),
        actions: [
          Padding(
            padding: EdgeInsets.symmetric(horizontal: 8.0),
            child: Transform.rotate(
              angle: pi,
              child: IconButton(
                icon: Icon(Icons.arrow_back),
                onPressed: widget.backPressed,
              ),
            ),
          ),
        ],
      ),
      backgroundColor: Colors.white,
      body: PdfViewer.asset(
        'assets/adhkar.pdf',
        controller: widget.controller,
        params: PdfViewerParams(
          // pages one under the other, full width, thin grey line between them (as before)
          margin: 0,
          backgroundColor: Color(0xffe0e0e0),
          pageDropShadow: null,
          layoutPages: (pages, params) {
            const gap = 6.0;
            final width =
                pages.fold<double>(0, (w, p) => max(w, p.width));
            final layouts = <Rect>[];
            var y = 0.0;
            for (final p in pages) {
              final h = p.height * width / p.width;
              layouts.add(Rect.fromLTWH(0, y, width, h));
              y += h + gap;
            }
            return PdfPageLayout(
                pageLayouts: layouts, documentSize: Size(width, y - gap));
          },
          onViewerReady: (document, controller) => _openRequestedPage(),
          // page number bubble on the right while scrolling, like the old viewer's scroll head
          viewerOverlayBuilder: (context, size, handleLinkTap) => [
            PdfViewerScrollThumb(
              controller: widget.controller,
              orientation: ScrollbarOrientation.right,
              thumbSize: const Size(44, 30),
              thumbBuilder: (context, thumbSize, pageNumber, controller) =>
                  Container(
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.horizontal(
                      left: Radius.circular(15)),
                  boxShadow: [
                    BoxShadow(color: Colors.black26, blurRadius: 3)
                  ],
                ),
                child: Text(
                  pageNumber == null || pageNumber < 1
                      ? ''
                      : AppUtils.englishToFarsi(number: '$pageNumber'),
                  style: TextStyle(fontSize: 13, color: Colors.black87),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  bool get wantKeepAlive => true;
}
