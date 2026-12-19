// Only operate on an existing process. Never activate or launch the target.
ObjC.import('AppKit')
function run([verb, target]) {
    const matches = $.NSWorkspace.sharedWorkspace.runningApplications.js.filter(app => {
        if (target === 'com.openai.sky.dive')
            return ObjC.unwrap(app.bundleIdentifier) === target
        return !app.bundleURL.isNil() &&
            ObjC.unwrap(app.bundleURL.URLByResolvingSymlinksInPath.path) === target
    })
    if (!matches.length) return
    if (matches.length !== 1) throw Error('Multiple instances running')
    const app = matches[0]
    if (verb === 'close') {
        if (ObjC.unwrap(app.bundleIdentifier) === 'com.apple.finder') {
            Application('Finder').windows().forEach(window => window.close())
        } else if (!app.terminate) {
            throw Error('Quit request declined')
        }
    } else if (verb === 'minimize' || verb === 'hide') {
        const processes = Application('System Events').applicationProcesses
        const process = processes.whose({unixId: app.processIdentifier})()[0]
        if (!process) return
        if (verb === 'hide') {
            process.visible = false
            return
        }
        for (const window of process.windows()) {
            const minimized = window.attributes.byName('AXMinimized')
            if (minimized.exists() && !minimized.value()) {
                minimized.value = true
                return
            }
        }
    } else throw Error('Unsupported action')
}
