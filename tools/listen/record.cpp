// Records what one program plays, and nothing else that is playing, to a file of
// stereo 32-bit float samples at 48 kHz.
//
//     record <process id> <seconds> <file>
//
// It prints the time of the first sample, in seconds since 1970. This is WASAPI's
// process loopback, in Windows 10 build 20348 and later. miniaudio has a field for
// it, but on the desktop it asks the device enumerator, which does not know the
// device: only ActivateAudioInterfaceAsync does. tools/listen builds and runs it.
#include <windows.h>
#include <audioclient.h>
#include <mmdeviceapi.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>

namespace
{
    // From audioclientactivationparams.h, which not every MinGW has.
    struct ActivationParams
    {
        int type = 1; // process loopback
        DWORD process = 0;
        int mode = 0; // that process and those it started
    };

    const GUID ID_CLIENT = {0x1CB9AD4C, 0xDBFA, 0x4c32, {0xB1, 0x78, 0xC2, 0xF5, 0x68, 0xA7, 0x03, 0xB2}};
    const GUID ID_CAPTURE = {0xC8ADBD64, 0xE71E, 0x48a0, {0xA4, 0xDE, 0x18, 0x5C, 0x39, 0x5C, 0xD3, 0x17}};
    const GUID ID_HANDLER = {0x41D949AB, 0x9862, 0x444A, {0x80, 0xF6, 0xC2, 0x61, 0x33, 0x4D, 0xA5, 0xEB}};
    const GUID ID_AGILE = {0x94EA2B94, 0xE9CC, 0x49E0, {0xC0, 0xFF, 0xEE, 0x64, 0xCA, 0x8F, 0x5B, 0x90}};
    const GUID ID_UNKNOWN = {0, 0, 0, {0xC0, 0, 0, 0, 0, 0, 0, 0x46}};

    struct Operation : IUnknown
    {
        virtual HRESULT STDMETHODCALLTYPE GetActivateResult(HRESULT *result, IUnknown **made) = 0;
    };
    struct Handler : IUnknown
    {
        virtual HRESULT STDMETHODCALLTYPE ActivateCompleted(Operation *operation) = 0;
    };

    // It lives on main's stack for the whole call, so its count means nothing.
    struct Done final : Handler
    {
        HANDLE event = CreateEventW(nullptr, TRUE, FALSE, nullptr);
        HRESULT result = E_FAIL;
        IUnknown *made = nullptr;

        HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id, void **out) override
        {
            const bool known = IsEqualGUID(id, ID_HANDLER) || IsEqualGUID(id, ID_AGILE) || IsEqualGUID(id, ID_UNKNOWN);
            *out = known ? this : nullptr;
            return known ? S_OK : E_NOINTERFACE;
        }
        ULONG STDMETHODCALLTYPE AddRef() override { return 1; }
        ULONG STDMETHODCALLTYPE Release() override { return 1; }
        HRESULT STDMETHODCALLTYPE ActivateCompleted(Operation *operation) override
        {
            operation->GetActivateResult(&result, &made);
            SetEvent(event);
            return S_OK;
        }
    };

    using Activate = HRESULT(STDAPICALLTYPE *)(LPCWSTR, REFIID, PROPVARIANT *, Handler *, Operation **);

    double now()
    {
        return std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
    }

    int failed(const char *what, HRESULT hr)
    {
        std::fprintf(stderr, "no recording: %s, 0x%08lx\n", what, static_cast<unsigned long>(hr));
        return 1;
    }
}

int main(int argc, char **argv)
{
    if (argc != 4)
        return 2;
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    const auto activate = reinterpret_cast<Activate>(
        reinterpret_cast<void *>(GetProcAddress(LoadLibraryW(L"Mmdevapi.dll"), "ActivateAudioInterfaceAsync")));
    if (!activate)
        return failed("ActivateAudioInterfaceAsync", E_NOTIMPL);

    ActivationParams params;
    params.process = static_cast<DWORD>(std::atoi(argv[1]));
    PROPVARIANT given{};
    given.vt = VT_BLOB;
    given.blob.cbSize = sizeof(params);
    given.blob.pBlobData = reinterpret_cast<BYTE *>(&params);
    Done done;
    Operation *operation = nullptr;
    HRESULT hr = activate(L"VAD\\Process_Loopback", ID_CLIENT, &given, &done, &operation);
    if (FAILED(hr))
        return failed("activation", hr);
    WaitForSingleObject(done.event, 5000);
    if (FAILED(done.result) || !done.made)
        return failed("activation's end", done.result);
    auto *client = static_cast<IAudioClient *>(done.made);

    WAVEFORMATEX format{};
    format.wFormatTag = 3; // float
    format.nChannels = 2;
    format.nSamplesPerSec = 48000;
    format.wBitsPerSample = 32;
    format.nBlockAlign = 8;
    format.nAvgBytesPerSec = 48000 * 8;
    // It turns whatever the program plays into this format by itself.
    const DWORD flags = 0x00020000 /* loopback */ | 0x80000000 /* convert */ | 0x08000000 /* and well */;
    hr = client->Initialize(AUDCLNT_SHAREMODE_SHARED, flags, 2000000, 0, &format, nullptr);
    if (FAILED(hr))
        return failed("Initialize", hr);
    IAudioCaptureClient *capture = nullptr;
    hr = client->GetService(ID_CAPTURE, reinterpret_cast<void **>(&capture));
    if (FAILED(hr))
        return failed("GetService", hr);

    const size_t wanted = static_cast<size_t>(std::atof(argv[2]) * 48000.0) * 2u;
    std::vector<float> samples;
    samples.reserve(wanted + 96000);
    double began = 0.0, first = 0.0;
    size_t lost = 0;
    client->Start();
    const double until = now() + std::atof(argv[2]) + 3.0;
    while (samples.size() < wanted && now() < until)
    {
        UINT32 waiting = 0;
        while (SUCCEEDED(capture->GetNextPacketSize(&waiting)) && waiting)
        {
            BYTE *data = nullptr;
            UINT32 frames = 0;
            DWORD state = 0;
            UINT64 heard = 0; // when its first sample was played, by the system's own counter
            if (FAILED(capture->GetBuffer(&data, &frames, &state, nullptr, &heard)))
                break;
            const double at = static_cast<double>(heard) * 1e-7;
            if (began == 0.0)
            {
                LARGE_INTEGER ticks, rate;
                QueryPerformanceCounter(&ticks);
                QueryPerformanceFrequency(&rate);
                first = at;
                began = now() - (static_cast<double>(ticks.QuadPart) / static_cast<double>(rate.QuadPart) - at);
            }
            // A busy machine loses packets. What came after one goes where it was
            // heard, not up against what came before.
            const auto due = static_cast<size_t>(std::max(0.0, at - first) * 48000.0) * 2u;
            if (due > samples.size() + 960)
            {
                lost += due - samples.size();
                samples.resize(due, 0.f);
            }
            const auto *from = reinterpret_cast<const float *>(data);
            if (state & AUDCLNT_BUFFERFLAGS_SILENT)
                samples.insert(samples.end(), frames * 2u, 0.f);
            else
                samples.insert(samples.end(), from, from + frames * 2u);
            capture->ReleaseBuffer(frames);
        }
        Sleep(5);
    }
    client->Stop();
    std::FILE *file = std::fopen(argv[3], "wb");
    if (!file)
        return 1;
    std::fwrite(samples.data(), sizeof(float), samples.size(), file);
    std::fclose(file);
    std::printf("%.4f\n", began);
    if (lost)
        std::fprintf(stderr, "%.0f ms were lost\n", static_cast<double>(lost) / 96.0);
    return 0;
}
