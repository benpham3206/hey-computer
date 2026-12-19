const assert = require('node:assert/strict')
const vm = require('node:vm')
const fs = require('node:fs')
const apps = []
const events = []
const context = vm.createContext({
    ObjC: {import() {}, unwrap: x => x},
    $: {NSWorkspace: {sharedWorkspace: {runningApplications: {js: apps}}}},
    Application(name) {
        assert.equal(name, 'Finder')
        return {windows: () => [{close: () => events.push('close window')}]}
    }
})
vm.runInContext(fs.readFileSync(__dirname + '/../scripts/window_action.js', 'utf8'), context)
const path = '/Applications/Example.app'
const quit = () => context.run(['close', path])
const app = {
    bundleURL: {isNil: () => false, URLByResolvingSymlinksInPath: {path}},
    get terminate() { events.push('quit'); return false }
}
quit()
apps.push(app, app)
assert.throws(quit, /Multiple instances/)
assert.deepEqual(events, [])
apps.pop()
assert.throws(quit, /declined/)
app.bundleIdentifier = 'com.apple.finder'
quit()
assert.deepEqual(events, ['quit', 'close window'])
