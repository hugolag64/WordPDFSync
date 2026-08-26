from wordpdfsync.word.com_runtime import PyWin32ComRuntime


def test_runtime_loads_pywin32_lazily():
    calls = []

    class FakePythonCom:
        def CoInitialize(self):
            calls.append("initialize")

        def CoUninitialize(self):
            calls.append("uninitialize")

    class FakeClient:
        def DispatchEx(self, name):
            calls.append(("dispatch", name))
            return object()

    modules = {
        "pythoncom": FakePythonCom(),
        "win32com.client": FakeClient(),
    }
    runtime = PyWin32ComRuntime(module_loader=modules.__getitem__)

    runtime.initialize()
    application = runtime.create_application()
    runtime.uninitialize()

    assert application is not None
    assert calls == [
        "initialize",
        ("dispatch", "Word.Application"),
        "uninitialize",
    ]
