import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:uuid/uuid.dart';

class StorageService {
  static const _storage = FlutterSecureStorage();
  static const _keyTcNo = 'sc_tc_no';
  static const _keyDeviceId = 'sc_cihaz_id';

  Future<String> getOrCreateDeviceId() async {
    var id = await _storage.read(key: _keyDeviceId);
    if (id == null || id.isEmpty) {
      id = const Uuid().v4();
      await _storage.write(key: _keyDeviceId, value: id);
    }
    return id;
  }

  Future<String?> getTcNo() async => _storage.read(key: _keyTcNo);

  Future<void> saveTcNo(String tcNo) async {
    await _storage.write(key: _keyTcNo, value: tcNo);
  }

  Future<void> clearTcNo() async {
    await _storage.delete(key: _keyTcNo);
  }
}
