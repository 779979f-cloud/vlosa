[app]

# (str) Title of your application
title = Shop Manager

# (str) Package name
package.name = shopmanager

# (str) Package domain (needed for android/ios packaging)
package.domain = org.yousef

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include
source.include_exts = py,png,jpg,kv,atlas,json,db,ttf,otf

# (str) Application versioning
version = 1.0.0

# (list) Application requirements
requirements = python3,kivy,kivymd,pillow,pyjnius

# (list) Permissions
android.permissions = INTERNET,CAMERA,CALL_PHONE,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

# (int) Target Android API
android.api = 33

# (int) Minimum API your APK will support (أندرويد 5 فما فوق)
android.minapi = 21

# (str) Android build tools version
android.buildtools = 33.0.2

# (str) Recommended NDK version by p4a
android.ndk = 28c

# (list) Android architectures - arm64-v8a + armeabi-v7a = يعمل على أغلب أجهزة
# سامسونج وشاومي وموتورولا وهواوي وجميع الأجهزة الحديثة والقديمة
android.archs = arm64-v8a,armeabi-v7a

# (bool) Indicate whether the screen should stay awake
android.wakelock = False

# (bool) Copy library instead of making a libpymodules.so
android.copy_libs = 1

# (bool) Accept SDK licenses automatically - مهم جداً للبناء التلقائي في GitHub
android.accept_sdk_license = True

# (str) Debug APK artifact
android.debug_artifact = apk

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug)
log_level = 2

# (int) Display warning if buildozer is run as root (0 = False, 1 = True)
warn_on_root = 0
