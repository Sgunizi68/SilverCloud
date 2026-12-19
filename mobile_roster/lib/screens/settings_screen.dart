import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'change_employee_screen.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Ayarlar')),
      body: ListView(
        children: [
          ListTile(
            leading: const Icon(Icons.location_on),
            title: const Text('Konum İzinleri'),
            onTap: () => Geolocator.openAppSettings(),
          ),
          ListTile(
            leading: const Icon(Icons.swap_horiz),
            title: const Text('Çalışan Değiştir'),
            onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ChangeEmployeeScreen())),
          ),
          const ListTile(
            leading: Icon(Icons.info_outline),
            title: Text('Uygulama Sürümü'),
            subtitle: Text('1.0.0'),
          ),
        ],
      ),
    );
  }
}
