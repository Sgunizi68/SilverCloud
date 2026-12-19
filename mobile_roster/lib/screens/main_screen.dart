import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../services/storage_service.dart';
import 'change_employee_screen.dart';
import 'settings_screen.dart';

class MainScreen extends StatefulWidget {
  const MainScreen({super.key});

  @override
  State<MainScreen> createState() => _MainScreenState();
}

class _MainScreenState extends State<MainScreen> {
  Map<String, dynamic>? _status;
  String _locationStatus = 'Kontrol bekleniyor';
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _loadStatus();
  }

  Future<void> _loadStatus() async {
    setState(() => _loading = true);
    try {
      final storage = StorageService();
      final tc = await storage.getTcNo() ?? '';
      final cihazId = await storage.getOrCreateDeviceId();
      final res = await ApiService().getEmployeeStatus(tcNo: tc, cihazId: cihazId);
      setState(() => _status = res);
    } catch (_) {}
    setState(() => _loading = false);
  }

  Future<void> _checkLocationNow() async {
    setState(() => _locationStatus = 'Konum alınıyor...');
    final res = await LocationService.performCheckNow();
    setState(() {
      if (res['success'] == true) {
        final inside = res['is_inside'] == true ? 'Bölge İçinde' : 'Bölge Dışında';
        _locationStatus = '$inside (${res['distance_m']} m)';
      } else {
        _locationStatus = res['message']?.toString() ?? 'Konum alınamadı';
      }
    });
    await _loadStatus();
  }

  @override
  Widget build(BuildContext context) {
    final emp = _status?['employee'] as Map<String, dynamic>?;
    final last = _status?['last_action'] as Map<String, dynamic>?;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Mobil Roster'),
        actions: [
          IconButton(
            icon: const Icon(Icons.swap_horiz),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ChangeEmployeeScreen())),
          ),
          IconButton(
            icon: const Icon(Icons.settings),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SettingsScreen())),
          ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : Padding(
              padding: const EdgeInsets.all(16),
              child: ListView(
                children: [
                  Card(
                    child: ListTile(
                      title: Text('${emp?['adi'] ?? ''} ${emp?['soyadi'] ?? ''}'),
                      subtitle: Text('Şube: ${emp?['sube_adi'] ?? '-'}'),
                      trailing: const Icon(Icons.verified_user, color: Colors.green),
                    ),
                  ),
                  Card(
                    child: ListTile(
                      title: const Text('Son İşlem'),
                      subtitle: Text('${last?['islem_tipi'] ?? 'Kayıt Yok'} - ${last?['kayit_zamani'] ?? '-'}'),
                    ),
                  ),
                  Card(
                    child: ListTile(
                      title: const Text('Konum Durumu'),
                      subtitle: Text(_locationStatus),
                      trailing: ElevatedButton(
                        onPressed: _checkLocationNow,
                        child: const Text('Kontrol Et'),
                      ),
                    ),
                  ),
                ],
              ),
            ),
    );
  }
}
