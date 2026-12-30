// swift-tools-version: 5.9
// Projekt aplikace pro Swift Playgrounds (iPad) i Xcode. Nastavení se drží šablony prázdné aplikace.
import PackageDescription
import AppleProductTypes

let package = Package(
    name: "Technik v akci",
    platforms: [.iOS("17.0")],
    products: [
        .iOSApplication(
            name: "Technik v akci",
            targets: ["AppModule"],
            bundleIdentifier: "cz.technikvakci.hra2",
            displayVersion: "1.0",
            bundleVersion: "1",
            appIcon: .placeholder(icon: .magicWand),
            accentColor: .presetColor(.orange),
            supportedDeviceFamilies: [.pad, .phone],
            supportedInterfaceOrientations: [.portrait, .landscapeRight, .landscapeLeft, .portraitUpsideDown(.when(deviceFamilies: [.pad]))]
        )
    ],
    targets: [
        .executableTarget(name: "AppModule", path: ".", resources: [.process("Resources")])
    ]
)
