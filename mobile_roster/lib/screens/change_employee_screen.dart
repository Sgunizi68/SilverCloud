import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../services/storage_service.dart';
import 'main_screen.dart';

class ChangeEmployeeScreen extends StatefulWidget {
  const ChangeEmployeeScreen({super.key});

  @override
  State<ChangeEmployeeScreen> createState() => _ChangeEmployeeScreenState();
}

class _ChangeEmployeeScreenState extends State<ChangeEmployeeScreen> {
  final _tcController = TextEditingController();
  bool _loading = false;
  String? _message;

  Future<void> _reassign() async {
    final tc = _tcController.text.trim();
    if (tc.length != 11) {
      setState(() => _message = '11 haneli T.C. Kimlik No giriniz.');
      return;
    }
    setState(() => _loading = true);
    try {
      final storage = StorageService();
      final cihazId = await storage.getOrCreateDeviceId();
      final res = await ApiService().reassignEmployee(newTcNo: tc, cihazId: cihazId);
      if (res['success'] == true) {
        await storage.saveTcNo(tc);
        if (!mounted) return;
        Navigator.of(context).pushAndRemoveUntil(
          MaterialPageRoute(builder: (_) => const MainScreen()),
          (_) => false,
        );
      } else {
        setState(() => _message = res['message']?.toString());
      }
    } catch (e) {
      setState(() => _message = 'Hata: $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Çalışan Değiştir')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            TextField(
              controller: _tcController,
              keyboardType: TextInputType.number,
              maxLength: 11,
              decoration: const InputDecoration(labelText: 'Yeni T.C. Kimlik No', border: OutlineInputBorder()),
            ),
            if (_message != null) Text(_message!, style: const TextStyle(color: Colors.red)),
            const SizedBox(height: 16),
            ElevatedButton(onPressed: _loading ? null : _reassign, child: const Text('Çalışanı Değiştir')),
          ],
        ),
      ),
    );
  }
}
