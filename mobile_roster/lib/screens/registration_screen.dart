import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../services/storage_service.dart';
import 'main_screen.dart';

class RegistrationScreen extends StatefulWidget {
  const RegistrationScreen({super.key});

  @override
  State<RegistrationScreen> createState() => _RegistrationScreenState();
}

class _RegistrationScreenState extends State<RegistrationScreen> {
  final _tcController = TextEditingController();
  bool _loading = false;
  String? _error;

  Future<void> _submit() async {
    final tc = _tcController.text.trim();
    if (tc.length != 11) {
      setState(() => _error = 'Lütfen 11 haneli T.C. Kimlik No giriniz.');
      return;
    }
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final storage = StorageService();
      final cihazId = await storage.getOrCreateDeviceId();
      final res = await ApiService().verifyEmployee(tcNo: tc, cihazId: cihazId);
      if (res['success'] == true) {
        await storage.saveTcNo(tc);
        if (!mounted) return;
        Navigator.of(context).pushReplacement(
          MaterialPageRoute(builder: (_) => const MainScreen()),
        );
      } else {
        setState(() => _error = res['message']?.toString() ?? 'Doğrulama başarısız.');
      }
    } catch (e) {
      setState(() => _error = 'Bağlantı hatası: $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('SilverCloud Mobil Roster')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.badge, size: 64, color: Color(0xFF3B82F6)),
            const SizedBox(height: 16),
            const Text('Çalışan Doğrulama', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            const SizedBox(height: 16),
            TextField(
              controller: _tcController,
              keyboardType: TextInputType.number,
              maxLength: 11,
              decoration: const InputDecoration(
                labelText: 'T.C. Kimlik Numarası',
                border: OutlineInputBorder(),
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: 8),
              Text(_error!, style: const TextStyle(color: Colors.red)),
            ],
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: _loading ? null : _submit,
                child: _loading ? const CircularProgressIndicator() : const Text('Doğrula ve Devam Et'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
