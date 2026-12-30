// swift-tools-version: 5.9
// Projekt aplikace pro Swift Playgrounds (iPad) i Xcode.
import PackageDescription
import AppleProductTypes

let package = Package(
    name: "Technik v akci",
    platforms: [.iOS("17.0")],
    products: [
        .iOSApplication(
            name: "Technik v akci",
            targets: ["AppModule"],
            bundleIdentifier: "cz.technikvakci.ipad",
            displayVersion: "1.0",
            bundleVersion: "1",
            supportedDeviceFamilies: [.pad],
            supportedInterfaceOrientations: [.landscapeRight, .landscapeLeft]
        )
    ],
    targets: [
        .executableTarget(name: "AppModule", path: ".", resources: [.process("Resources")])
    ]
)
