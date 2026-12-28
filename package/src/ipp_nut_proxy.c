// Eaton IPP to NUT proxy.

#include "nut_handler.h"

#include <arpa/inet.h>
#include <libgen.h>
#include <limits.h>
#include <netinet/in.h>
#include <pthread.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define NUT_DEFAULT_PORT 3493
#define MAX_LINE 256

static void* serve_client(void* arg)
{
    nut_client_t client = { .fd = (int)(intptr_t)arg };

    struct sockaddr_in addr = {0};
    socklen_t addr_len = sizeof(addr);
    getpeername(client.fd, (struct sockaddr*)&addr, &addr_len);

    char addr_str[INET_ADDRSTRLEN];
    inet_ntop(AF_INET, &addr.sin_addr, addr_str, sizeof(addr_str));
    fprintf(stderr, "Accepted connection from %s:%u\n", addr_str, ntohs(addr.sin_port));

    FILE* in = fdopen(client.fd, "r");
    if (!in)
    {
        perror("fdopen");
        close(client.fd);
        return NULL;
    }

    char line[MAX_LINE + 1];
    while (fgets(line, sizeof(line), in))
    {
        char* newline = strchr(line, '\n');
        if (!newline)
        {
            break;
        }

        *newline = '\0';

        if (!nut_handle_command(&client, line))
        {
            break;
        }
    }

    fprintf(stderr, "Client %s:%u disconnected\n", addr_str, ntohs(addr.sin_port));

    fclose(in);
    return NULL;
}

// LOW_BATTERY_FILE is a relative path, and the shutdown script of IPP writes the file into the folder of the
// executable.
static int enter_own_folder(void)
{
    char exe[PATH_MAX];
    ssize_t len = readlink("/proc/self/exe", exe, sizeof(exe) - 1);
    if (len < 0)
    {
        perror("readlink");
        return -1;
    }

    exe[len] = '\0';
    if (chdir(dirname(exe)) != 0)
    {
        perror("chdir");
        return -1;
    }

    return 0;
}

// The kernel binds an address of this host alone. A comparison of the two ends of the connection would refuse DSM,
// which connects to a second address of a network port from the first address of that port. When no socket is left,
// the bind fails too, and the proxy refuses the peer.
static bool is_own_address(struct in_addr address)
{
    int sock = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in addr = { .sin_family = AF_INET, .sin_addr = address };
    bool own = bind(sock, (const struct sockaddr*)&addr, sizeof(addr)) == 0;
    close(sock);

    return own;
}

int main(void)
{
    // SIGPIPE commonly happens when writing to a client socket after the client already
    // disconnected. We gracefully handle this case by checking the return value.
    signal(SIGPIPE, SIG_IGN);

    if (enter_own_folder() != 0)
    {
        return 1;
    }

    int sock = socket(AF_INET, SOCK_STREAM, 0);
    if (sock < 0)
    {
        perror("socket");
        return 1;
    }

    int opt = 1;
    if (setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)) < 0)
    {
        perror("setsockopt");
        return 1;
    }

    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons(NUT_DEFAULT_PORT);
    if (bind(sock, (const struct sockaddr*)&addr, sizeof(addr)) < 0)
    {
        perror("bind");
        return 1;
    }

    if (listen(sock, 16) < 0)
    {
        perror("listen");
        return 1;
    }

    while (1)
    {
        struct sockaddr_in client_addr;
        socklen_t client_len = sizeof(client_addr);
        int client_fd = accept(sock, (struct sockaddr*)&client_addr, &client_len);
        if (client_fd < 0)
        {
            perror("accept");
            continue;
        }

        if (!is_own_address(client_addr.sin_addr))
        {
            fprintf(stderr, "Refused connection from %s\n", inet_ntoa(client_addr.sin_addr));
            close(client_fd);
            continue;
        }

        pthread_t tid;
        int err = pthread_create(&tid, NULL, serve_client, (void*)(intptr_t)client_fd);
        if (err != 0)
        {
            fprintf(stderr, "pthread_create: %s\n", strerror(err));
            close(client_fd);
            continue;
        }

        pthread_detach(tid);
    }
}
