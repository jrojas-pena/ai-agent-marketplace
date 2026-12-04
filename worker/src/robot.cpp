#include <curl/curl.h>

#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdlib>
#include <iostream>
#include <string>
#include <thread>

static std::atomic<bool> detener{false};
static_assert(std::atomic<bool>::is_always_lock_free);

static void manejar_senal(int) { detener = 1; }

static size_t descartar(char*, size_t tam, size_t n, void*) { return tam * n; }

static void ejecutar_ciclo(const std::string& url, const std::string& token) {
    CURL* curl = curl_easy_init();
    if (!curl) return;
    std::string encabezado = "X-Internal-Token: " + token;
    curl_slist* encabezados = curl_slist_append(nullptr, encabezado.c_str());
    curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, encabezados);
    curl_easy_setopt(curl, CURLOPT_POSTFIELDS, "");
    curl_easy_setopt(curl, CURLOPT_NOSIGNAL, 1L);
    curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT, 3L);
    curl_easy_setopt(curl, CURLOPT_TIMEOUT, 25L);
    curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, descartar);
    long codigo = 0;
    CURLcode resultado = curl_easy_perform(curl);
    curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &codigo);
    if (resultado != CURLE_OK || codigo != 200) {
        std::cerr << "[robot] " << url << " HTTP " << codigo << " " << curl_easy_strerror(resultado) << std::endl;
    }
    curl_slist_free_all(encabezados);
    curl_easy_cleanup(curl);
}

static void ciclo_periodico(const std::string& url, const std::string& token, int segundos) {
    using namespace std::chrono;
    auto siguiente = steady_clock::now();
    while (!detener) {
        ejecutar_ciclo(url, token);
        siguiente += std::chrono::seconds(segundos);
        if (siguiente < steady_clock::now()) siguiente = steady_clock::now();
        while (!detener && steady_clock::now() < siguiente) {
            std::this_thread::sleep_for(milliseconds(50));
        }
    }
}

int main() {
    std::signal(SIGTERM, manejar_senal);
    std::signal(SIGINT, manejar_senal);
    const char* backend = std::getenv("BACKEND_URL");
    const char* token = std::getenv("WORKER_TOKEN");
    if (!token || !*token || curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK) return 1;
    const std::string base = backend ? backend : "http://backend:8000";
    std::cout << "[robot] Aprobaciones cada 60 s y despacho cada segundo." << std::endl;
    std::thread aprobaciones(ciclo_periodico, base + "/api/internal/aprobaciones", token, 60);
    ciclo_periodico(base + "/api/internal/despacho", token, 1);
    aprobaciones.join();
    curl_global_cleanup();
}
