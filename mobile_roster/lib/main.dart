import 'package:flutter/material.dart';
import 'screens/registration_screen.dart';
import 'screens/main_screen.dart';
import 'services/storage_service.dart';
import 'services/location_service.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await LocationService.initializeBackgroundMonitoring();
  final tcNo = await StorageService().getTcNo();
  runApp(SilverCloudMobilRosterApp(isRegistered: tcNo != null && tcNo.isNotEmpty));
}

class SilverCloudMobilRosterApp extends StatelessWidget {
  final bool isRegistered;
  const SilverCloudMobilRosterApp({super.key, required this.isRegistered});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'SilverCloud Mobil Roster',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF3B82F6)),
        useMaterial3: true,
      ),
      home: isRegistered ? const MainScreen() : const RegistrationScreen(),
    );
  }
}
