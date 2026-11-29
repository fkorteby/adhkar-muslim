import 'package:adhkar_flutter/routes/routes.dart';
import 'package:adhkar_flutter/routes/routes_generator.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(AnnotatedRegion<SystemUiOverlayStyle>(
    child: const MyApp(),
    //
    value: SystemUiOverlayStyle(
        statusBarColor: Colors.transparent,
        statusBarIconBrightness: Brightness.dark),
  ));
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  // This widget is the root of your application.
  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: () {
        FocusScope.of(context).requestFocus(FocusNode());
      },
      child: MaterialApp(
        debugShowCheckedModeBanner: false,
        initialRoute: Routes.SPLASH_SCREEN,
        onGenerateRoute: RouteGenerator.generateRoute,
        theme: ThemeData(
          // Material 3 is the default since Flutter 3.16: keep the Material 2 look the
          // app was designed with (white backgrounds, same app bar and spinner colours).
          useMaterial3: false,
          fontFamily: 'NotoKufiArabic',
        ),
      ),
    );
  }
}
