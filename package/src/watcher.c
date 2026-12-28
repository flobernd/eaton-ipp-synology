#include "watcher.h"
#include "nut_server.h"

#include <stdbool.h>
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
    bool low_battery;
} watcher_t;

static void set_low_battery(watcher_t* watcher, bool low_battery)
{
    // The signal script creates the file and then writes to it, so one signal gives several events.
    if (watcher->low_battery == low_battery)
    {
        return;
    }

    const nut_ups_variable_t* status = low_battery ? &status_oblb : &status_ol;
    kv_store_set(watcher->ups->ups_variables, status->name, status);
    watcher->low_battery = low_battery;
    fprintf(stderr, "Changed ups.status to \"%s\"\n", status->value);
}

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
            set_low_battery(watcher, !(last_event->mask & IN_DELETE));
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

    // The thread alone uses it once pthread_create ran.
    static watcher_t watcher;
    watcher.ups = ups;
    watcher.inotify_fd = inotify_fd;

    // The look comes after the watch, so a signal between the two still gives an event.
    char lb_path[PATH_MAX];
    snprintf(lb_path, sizeof(lb_path), "%s/lb_timestamp", dir);
    set_low_battery(&watcher, access(lb_path, F_OK) == 0);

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
