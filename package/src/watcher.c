#include "watcher.h"
#include "nut_server.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/inotify.h>
#include <limits.h>
#include <libgen.h>
#include <errno.h>
#include <stdatomic.h>
#include <pthread.h>

static const nut_ups_variable_t status_ol = { "ups.status", NUT_VAR_TYPE_STRING, "OL" };
static const nut_ups_variable_t status_oblb = { "ups.status", NUT_VAR_TYPE_STRING, "OB LB" };

typedef struct
{
    nut_ups_t* ups;
    int inotify_fd;
} watcher_t;

static void* signal_watcher_thread_fn(void* arg)
{
    watcher_t* watcher = (watcher_t*)arg;

    char event_buf[4096]
    __attribute__ ((aligned(__alignof__(struct inotify_event))));

    while (1)
    {
        ssize_t num_read = read(watcher->inotify_fd, event_buf, sizeof(event_buf));
        if (num_read < 0)
        {
            if (errno == EINTR)
            {
                continue;
            }

            perror("read (inotify)");
            exit(1);
        }

        struct inotify_event* last_event = NULL;

        for (char* ptr = event_buf; ptr < event_buf + num_read; )
        {
            struct inotify_event* event = (struct inotify_event*)ptr;
            if (event->mask & IN_IGNORED)
            {
                fprintf(stderr, "The kernel removed the watch on the folder of the signal file.\n");
                exit(1);
            }

            if (event->len > 0 && strcmp(event->name, "lb_timestamp") == 0)
            {
                last_event = event;
            }

            ptr += sizeof(struct inotify_event) + event->len;
        }

        if (last_event)
        {
            const nut_ups_variable_t* status = (last_event->mask & IN_DELETE) ? &status_ol : &status_oblb;
            kv_store_set(watcher->ups->ups_variables, "ups.status", status);
        }
    }
}

int signal_watcher_start(nut_ups_t* ups)
{
    // Get directory of the current executable.
    char buf[PATH_MAX];
    ssize_t len = readlink("/proc/self/exe", buf, sizeof(buf) - 1);
    if (len < 0)
    {
        perror("readlink");
        return -1;
    }
    buf[len] = '\0';

    char* dir = dirname(buf);

    // Delete existing 'lb_timestamp' file on startup to ensure we start in "OL" state.
    char lb_path[PATH_MAX];
    snprintf(lb_path, sizeof(lb_path), "%s/lb_timestamp", dir);
    if (access(lb_path, F_OK) == 0)
    {
        if (remove(lb_path) != 0)
        {
            perror("remove(lb_timestamp)");
        }
    }

    int inotify_fd = inotify_init();
    if (inotify_fd < 0)
    {
        perror("inotify_init");
        return -1;
    }

    if (inotify_add_watch(inotify_fd, dir, IN_CREATE | IN_DELETE | IN_MODIFY | IN_MOVED_TO) < 0)
    {
        perror("inotify_add_watch");
        close(inotify_fd);
        return -1;
    }

    // The thread uses it until the process ends.
    static watcher_t watcher;
    watcher.ups = ups;
    watcher.inotify_fd = inotify_fd;

    pthread_t tid;
    int error = pthread_create(&tid, NULL, signal_watcher_thread_fn, &watcher);
    if (error != 0)
    {
        errno = error;
        perror("pthread_create");
        close(inotify_fd);
        return -1;
    }

    return 0;
}
