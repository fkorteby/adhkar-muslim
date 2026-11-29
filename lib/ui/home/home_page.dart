import 'dart:io';

import 'package:adhkar_flutter/models/model.dart';
import 'package:adhkar_flutter/models/parent_model.dart';
import 'package:adhkar_flutter/ui/home/bloc/home_bloc.dart';
import 'package:adhkar_flutter/ui/home/pages/first_page.dart';
import 'package:adhkar_flutter/ui/home/pages/second_page.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:pdfrx/pdfrx.dart';

/*
 * Home Page
*/
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  _HomeScreenState createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  List<ParentModel> parentModels = [];
  var _isLoading = false;
  late PdfViewerController controller;
  // page the index asks the PDF page to show (see SecondPage)
  final pageToOpen = ValueNotifier<int?>(null);

  late PageController pageController;
  var _currentPage = 1;

  @override
  void initState() {
    /*
      Init controller and pageView Controller
    */
    controller = PdfViewerController();
    pageController = PageController(
      initialPage: _currentPage,
      keepPage: true,
    );
    super.initState();
  }

  @override
  void dispose() {
    pageToOpen.dispose();
    pageController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    // WillPopScope is deprecated: PopScope keeps the same back button behaviour
    // (PDF -> back to the index, index -> close the app).
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, result) {
        if (didPop) return;
        if (_currentPage == 0) {
          // back to Index page
          pageController.animateToPage(1,
              duration: Duration(milliseconds: 150), curve: Curves.easeIn);
        } else {
          // close the app
          exit(0);
        }
      },
      child: Scaffold(
        backgroundColor: Colors.white,
        body: BlocProvider<HomeBloc>(
          create: (context) => HomeBloc()..add(GetData(context: context)),
          child: BlocListener<HomeBloc, HomeState>(
            listener: (context, state) {
              if (state is Loading) _isLoading = true;
              if (state is Success) {
                // retrieve parent models from asset
                // (setState: with bloc 9 nothing else rebuilds the page after the data
                // arrives - the old code relied on the page flip below to do it)
                setState(() {
                  parentModels = state.parentModels;
                  _isLoading = false;
                });
                // Show the PDF page for one frame, then the index, as before: the PDF
                // viewer is built once (kept alive) so its controller is attached
                // before the first tap on an entry.
                pageController.jumpToPage(0);
                WidgetsBinding.instance.addPostFrameCallback((_) {
                  if (mounted) pageController.jumpToPage(1);
                });
              }
              if (state is Failed) {
                _isLoading = false;
                // show SnackBar
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    backgroundColor: Colors.red.withValues(alpha: 0.4),
                    content: Text(state.msg),
                  ),
                );
              }
            },
            child: BlocBuilder<HomeBloc, HomeState>(
              builder: (context, state) {
                return PageView(
                  controller: pageController,
                  physics: NeverScrollableScrollPhysics(),
                  onPageChanged: (page) {
                    setState(() => _currentPage = page);
                  },
                  children: [
                    Visibility(
                      visible: !_isLoading,
                      child: SecondPage(
                        controller: controller,
                        pageToOpen: pageToOpen,
                        backPressed: () {
                          // back to index page
                          pageController.animateToPage(1,
                              duration: Duration(milliseconds: 150),
                              curve: Curves.easeIn);
                        },
                      ),
                    ),
                    _isLoading
                        ? SizedBox.shrink()
                        : FirstPage(
                            // A new list (data loaded) = a new index page state. With bloc 9
                            // the data can arrive before the first frame, and the page built
                            // with the empty list would be kept (bloc 6 was slower).
                            key: ObjectKey(parentModels),
                            parentModels: parentModels,
                            onPressed: (Model model) {
                              setState(() {
                                // going to pdf page with page number
                                pageController.animateToPage(
                                  0,
                                  duration: Duration(milliseconds: 150),
                                  curve: Curves.easeIn,
                                );
                                // null first: tapping the same entry again still
                                // brings the page back to its top
                                pageToOpen.value = null;
                                pageToOpen.value = model.page;
                              });
                            },
                          ),
                  ],
                );
              },
            ),
          ),
        ),
      ),
    );
  }
}
