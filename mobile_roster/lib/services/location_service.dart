import 'dart:io';
import 'package:geolocator/geolocator.dart';
import 'package:uuid/uuid.dart';
import 'package:workmanager/workmanager.dart';
import 'api_service.dart';
import 'storage_service.dart';

const String kLocationTaskName = 'silvercloud_periodic_location_check';

@pragma('vm:entry-point')
void callbackDispatcher() {
  Workmanager().executeTask((task, inputData) async {
    if (task == kLocationTaskName) {
      await LocationService.performBackgroundCheck();
    }
    return Future.value(true);
  });
}

class LocationService {
  static Future<void> initializeBackgroundMonitoring() async {
    await Workmanager().initialize(callbackDispatcher, isInDebugMode: false);
    await Workmanager().registerPeriodicTask(
      kLocationTaskName,
      kLocationTaskName,
      frequency: const Duration(minutes: 15),
      constraints: Constraints(networkType: NetworkType.connected),
    );
  }

  static Future<Map<String, dynamic>> performCheckNow() async {
    final storage = StorageService();
    final tcNo = await storage.getTcNo();
    final cihazId = await storage.getOrCreateDeviceId();
    if (tcNo == null || tcNo.isEmpty) {
      return {'success': false, 'message': 'Kayıtlı çalışan bulunamadı.'};
    }

    final serviceEnabled = await Geolocator.isLocationServiceEnabled();
    if (!serviceEnabled) {
      return {'success': false, 'message': 'Konum servisleri kapalı.'};
    }

    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }
    if (permission == LocationPermission.denied ||
        permission == LocationPermission.deniedForever) {
      return {'success': false, 'message': 'Konum izni verilmedi.'};
    }

    final pos = await Geolocator.getCurrentPosition(
      desiredAccuracy: LocationAccuracy.high,
    );

    final api = ApiService();
    return api.submitLocationCheck(
      tcNo: tcNo,
      cihazId: cihazId,
      requestId: const Uuid().v4(),
      enlem: pos.latitude,
      boylam: pos.longitude,
      konumDogruluguM: pos.accuracy,
      istemciZamani: DateTime.now().toUtc().toIso8601String(),
      platform: Platform.isIOS ? 'iOS' : 'Android',
    );
  }

  static Future<void> performBackgroundCheck() async {
    try {
      await performCheckNow();
    } catch (_) {
      // Technical failures never count as outside-geofence observations.
    }
  }
}
