import 'dart:io';

import 'package:path/path.dart' as p;

final _executableDirectory = p.dirname(Platform.resolvedExecutable);
final desktopResources = Platform.isMacOS
    ? p.join(p.dirname(_executableDirectory), 'Resources')
    : _executableDirectory;
final desktopHelpers = Platform.isMacOS
    ? p.join(p.dirname(_executableDirectory), 'Helpers')
    : p.join(_executableDirectory, 'libexec');
