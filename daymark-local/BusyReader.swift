// Local availability bridge. Never read titles, notes, contacts or locations.
import AppKit
import EventKit
import Foundation

func statusText() -> String {
    switch EKEventStore.authorizationStatus(for: .event) {
    case .fullAccess: return "granted"
    case .notDetermined: return "notDetermined"
    case .writeOnly: return "writeOnly"
    case .restricted: return "restricted"
    case .denied: return "denied"
    default: return "unavailable"
    }
}

@MainActor
final class BusyReader: NSObject, NSApplicationDelegate {
    private let store = EKEventStore()
    private var destination: URL?
    private var window: (Date, Date)?
    private var finished=false

    func applicationDidFinishLaunching(_ note:Notification) {
        let args = Array(CommandLine.arguments.dropFirst())
        guard args.count == 4, let token=UUID(uuidString:args[1]),
              let a = Double(args[2]),let b = Double(args[3]), b>a, b-a <= 366*86400 else {
            NSApp.terminate(nil); return
        }
        let root = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/Daymark/bridge", isDirectory:true)
        destination=root.appendingPathComponent(token.uuidString+".json")
        window=(Date(timeIntervalSince1970:a),Date(timeIntervalSince1970:b))
        let access=statusText()
        if args[0]=="read" && (access=="notDetermined" || access=="writeOnly") {
            NSApp.activate()
            store.requestFullAccessToEvents { granted, error in
                DispatchQueue.main.async {
                    self.finish(status:statusText(),read:granted && error==nil)
                }
            }
            return
        }
        finish(status:access,read:args[0]=="read" && access=="granted")
    }

    private func finish(status:String,read:Bool) {
        guard !finished,let url=destination,let (first,last)=window else {return}
        finished=true
        var times=[[Int]]()
        if read && status=="granted" {
            let predicate=store.predicateForEvents(withStart:first, end:last, calendars:nil)
            for event in store.events(matching:predicate) {
                guard event.availability != .free, event.status != .canceled,
                      let start=event.startDate,let end=event.endDate, start<end else {continue}
                let s=Int(max(first,start).timeIntervalSince1970.rounded(.down))
                let e=Int(min(last,end).timeIntervalSince1970.rounded(.up))
                if s<e { times.append([s,e]) }
            }
        }
        do {
            let body:[String:Any]=["status":status,"times":times,"read":read]
            let bytes=try JSONSerialization.data(withJSONObject:body)
            try bytes.write(to:url,options:[.atomic])
            try FileManager.default.setAttributes([.posixPermissions:0o600],ofItemAtPath:url.path)
        } catch { /* No partial results. The caller handles a missing response. */ }
        NSApp.terminate(nil)
    }
}

@main
struct DaymarkBusyApp {
    @MainActor static func main() {
        let app=NSApplication.shared
        let handler=BusyReader()
        app.setActivationPolicy(.accessory)
        app.delegate=handler
        withExtendedLifetime(handler) { app.run() }
    }
}
