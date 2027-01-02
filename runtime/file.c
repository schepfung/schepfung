#define _POSIX_C_SOURCE 200809L

#include "file.h"

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int sch_file_open(const char *path, enum sch_file_access access,
                  enum sch_file_existence existence, enum sch_file_write_mode mode,
                  int *descriptor)
{
    int flags;
    switch (access) {
    case SCH_FILE_READ:
        if (existence != SCH_FILE_OPEN_EXISTING || mode != SCH_FILE_OVERWRITE_FROM_START) {
            return EINVAL;
        }
        flags = O_RDONLY;
        break;
    case SCH_FILE_WRITE:
        flags = O_WRONLY;
        break;
    case SCH_FILE_READ_WRITE:
        flags = O_RDWR;
        break;
    default:
        return EINVAL;
    }

    switch (existence) {
    case SCH_FILE_OPEN_EXISTING: break;
    case SCH_FILE_CREATE_IF_MISSING: flags |= O_CREAT; break;
    case SCH_FILE_CREATE_NEW: flags |= O_CREAT | O_EXCL; break;
    default: return EINVAL;
    }

    switch (mode) {
    case SCH_FILE_OVERWRITE_FROM_START: break;
    case SCH_FILE_TRUNCATE: flags |= O_TRUNC; break;
    case SCH_FILE_APPEND: flags |= O_APPEND; break;
    default: return EINVAL;
    }

    int opened;
    do {
        opened = open(path, flags | O_CLOEXEC, 0666);
    } while (opened == -1 && errno == EINTR);
    if (opened == -1) {
        return errno;
    }
    *descriptor = opened;
    return 0;
}

/* Core strings carry a byte length and can contain embedded NUL bytes. */
int sch_file_open_path(const char *path, size_t length, enum sch_file_access access,
                       enum sch_file_existence existence, enum sch_file_write_mode mode,
                       int *descriptor)
{
    if (length == SIZE_MAX || memchr(path, '\0', length) != NULL) {
        return EINVAL;
    }

    char *terminated = malloc(length + 1);
    if (terminated == NULL) {
        return ENOMEM;
    }
    memcpy(terminated, path, length);
    terminated[length] = '\0';
    int error = sch_file_open(terminated, access, existence, mode, descriptor);
    free(terminated);
    return error;
}

int sch_file_read_byte(int descriptor, int *byte_or_eof)
{
    uint8_t byte;
    ssize_t count;
    do {
        count = read(descriptor, &byte, sizeof byte);
    } while (count == -1 && errno == EINTR);
    if (count == -1) {
        return errno;
    }
    *byte_or_eof = count == 0 ? -1 : byte;
    return 0;
}

int sch_file_write_byte(int descriptor, uint8_t byte)
{
    ssize_t count;
    do {
        count = write(descriptor, &byte, sizeof byte);
    } while (count == -1 && errno == EINTR);
    if (count == -1) {
        return errno;
    }
    return count == sizeof byte ? 0 : EIO;
}

int sch_file_close(int descriptor)
{
    return close(descriptor) == 0 ? 0 : errno;
}

struct sch_file_owner {
    struct sch_file_owner *next;
    struct sch_file_owner *retained_next;
    int descriptor;
    int close_error;
};

static struct sch_file_owner *owners;

struct sch_file_owner *sch_file_scope_mark(void)
{
    return owners;
}

/* Core String stores a scalar count followed by one i32 cell per UTF-8 byte.
 * The compiler validates UTF-8 when building a String. */
static size_t core_string_byte_count(const int32_t *text)
{
    size_t length = 0;
    const int32_t *bytes = text + 1;
    for (int32_t i = 0; i < text[0]; ++i) {
        int32_t head = bytes[length];
        length += head < 0x80 ? 1 : head < 0xe0 ? 2 : head < 0xf0 ? 3 : 4;
    }
    return length;
}

int sch_file_open_error_reason(int code)
{
    // Keep these tags in step with the compiler's fileReasonMember.
    if (code == ENOENT)
        return 1;
    if (code == EACCES || code == EPERM)
        return 2;
    return 0;
}

int sch_file_open_core_string(const int32_t *text, int access, int existence, int mode)
{
    size_t length = core_string_byte_count(text);
    const int32_t *bytes = text + 1;

    char *path = malloc(length + 1);
    struct sch_file_owner *owner = malloc(sizeof *owner);
    if (path == NULL || owner == NULL) {
        free(owner);
        free(path);
        return -ENOMEM;
    }
    for (size_t index = 0; index < length; ++index) {
        if (bytes[index] == 0) {
            free(owner);
            free(path);
            return -EINVAL;
        }
        path[index] = (char)bytes[index];
    }
    path[length] = '\0';

    int descriptor;
    int error = sch_file_open(path, access, existence, mode, &descriptor);
    free(path);
    if (error != 0) {
        free(owner);
        return -error;
    }
    owner->descriptor = descriptor;
    owner->next = owners;
    owners = owner;
    return descriptor;
}

int sch_file_write_core_byte(int descriptor, int byte)
{
    if (byte < 0 || byte > UINT8_MAX) {
        return EINVAL;
    }

    /* Core owns the process signal disposition. Report EPIPE through
     * WriteError even when a pipe reader has already disconnected. */
    static int handles_broken_pipes;
    if (!handles_broken_pipes) {
        struct sigaction action = {0};
        action.sa_handler = SIG_IGN;
        sigemptyset(&action.sa_mask);
        if (sigaction(SIGPIPE, &action, NULL) == -1) {
            return errno;
        }
        handles_broken_pipes = 1;
    }

    /* Standard stream handles are distinct from owned file descriptors.
     * Flush only the corresponding stdio stream to preserve print order. */
    if (descriptor == -STDOUT_FILENO - 1) {
        if (fflush(stdout) == EOF) {
            return errno;
        }
        descriptor = STDOUT_FILENO;
    } else if (descriptor == -STDERR_FILENO - 1) {
        if (fflush(stderr) == EOF) {
            return errno;
        }
        descriptor = STDERR_FILENO;
    }
    return sch_file_write_byte(descriptor, (uint8_t)byte);
}

int sch_file_print_core_text(int descriptor, const int32_t *text, int newline)
{
    if (text != NULL) {
        size_t length = core_string_byte_count(text);
        for (size_t index = 0; index < length; ++index) {
            int error = sch_file_write_core_byte(descriptor, text[index + 1]);
            if (error != 0) return error;
        }
    }
    return newline ? sch_file_write_core_byte(descriptor, '\n') : 0;
}

int sch_file_print_core_integer(int descriptor, int32_t value, int newline)
{
    char text[16];
    int length = snprintf(text, sizeof text, "%d", (int)value);
    if (length < 0 || (size_t)length >= sizeof text) return EIO;
    for (int index = 0; index < length; ++index) {
        int error = sch_file_write_core_byte(descriptor, (unsigned char)text[index]);
        if (error != 0) return error;
    }
    return newline ? sch_file_write_core_byte(descriptor, '\n') : 0;
}

int sch_file_print_core_line(int descriptor, const int32_t *text)
{
    return sch_file_print_core_text(descriptor, text, 1);
}

int sch_file_print_core_integer_line(int descriptor, int32_t value)
{
    return sch_file_print_core_integer(descriptor, value, 1);
}

struct sch_input_string {
    struct sch_input_string *next;
    int32_t cells[];
};

/* Runtime strings can escape their producing call. Keep them alive until
 * process exit while the bootstrap has no general String ownership tracking. */
static struct sch_input_string *input_strings;
static int input_cleanup_registered;

static void free_input_strings(void)
{
    while (input_strings != NULL) {
        struct sch_input_string *current = input_strings;
        input_strings = current->next;
        free(current);
    }
}

static int32_t *allocate_string_cells(size_t size)
{
    if (size > (SIZE_MAX - sizeof(struct sch_input_string)) / sizeof(int32_t) - 1) {
        sch_file_free_failures(sch_file_scope_release(NULL));
        exit(1);
    }
    struct sch_input_string *string = malloc(sizeof *string + (size + 1) * sizeof(int32_t));
    if (string == NULL || (!input_cleanup_registered && atexit(free_input_strings) != 0)) {
        free(string);
        sch_file_free_failures(sch_file_scope_release(NULL));
        exit(1);
    }
    input_cleanup_registered = 1;
    string->next = input_strings;
    input_strings = string;
    return string->cells;
}

union sch_list_cell {
    int32_t index;
    int32_t integer;
    const void *value;
};

struct sch_argument_view {
    int32_t length;
    int32_t offset;
    const union sch_list_cell *items;
    bool has_values;
};

struct sch_argument_slice {
    struct sch_argument_view view;
    struct sch_argument_slice *next;
    union sch_list_cell items[];
};

static struct sch_argument_view process_views[2];
static struct sch_argument_slice *process_slices;

static void free_process_slices(void)
{
    while (process_slices != NULL) {
        struct sch_argument_slice *slice = process_slices;
        process_slices = slice->next;
        free(slice);
    }
}

static struct sch_argument_slice *allocate_list(size_t count, bool has_values)
{
    struct sch_argument_slice *list = malloc(sizeof *list + count * sizeof(*list->items));
    if (list == NULL || (process_slices == NULL && atexit(free_process_slices) != 0)) {
        free(list);
        sch_file_free_failures(sch_file_scope_release(NULL));
        exit(1);
    }
    list->view = (struct sch_argument_view){.length = (int32_t)count, .items = list->items,
                                            .has_values = has_values};
    list->next = process_slices;
    process_slices = list;
    return list;
}

struct sch_argument_view *sch_list_create(int32_t count)
{
    return &allocate_list((size_t)count, true)->view;
}

void sch_text_list_initialize(struct sch_argument_view *view, int32_t index, const int32_t *value)
{
    // The view is the first member of its owning allocation.
    struct sch_argument_slice *list = (struct sch_argument_slice *)view;
    list->items[index].value = value;
}

void sch_integer_list_initialize(struct sch_argument_view *view, int32_t index, int32_t value)
{
    struct sch_argument_slice *list = (struct sch_argument_slice *)view;
    list->items[index].integer = value;
}

int32_t sch_integer_list_at(const struct sch_argument_view *view, int32_t index)
{
    return view->items[index].integer;
}

static int32_t argument_index(const struct sch_argument_view *view, int32_t index)
{
    return view->items == NULL ? index + view->offset : view->items[index].index;
}

static char **process_argv;
static const int32_t **process_bytes;

static void free_process_bytes(void)
{
    free(process_bytes);
}

void sch_process_init(int32_t argc, char **argv)
{
    process_argv = argv;
    process_views[0] = (struct sch_argument_view){.length = argc};
    process_views[1] = argc > 0 ? (struct sch_argument_view){.length = argc - 1, .offset = 1}
                                : (struct sch_argument_view){0};
}

const struct sch_argument_view *sch_process_arguments(int32_t skip_name)
{
    return &process_views[skip_name];
}

const int32_t *sch_process_argument_at(const struct sch_argument_view *view, int32_t index)
{
    if (view->has_values)
        return view->items[index].value;
    if (process_bytes == NULL) {
        process_bytes = calloc((size_t)process_views[0].length, sizeof(*process_bytes));
        if (process_bytes == NULL || atexit(free_process_bytes) != 0) {
            free(process_bytes);
            sch_file_free_failures(sch_file_scope_release(NULL));
            exit(1);
        }
    }
    index = argument_index(view, index);
    if (process_bytes[index] == NULL) {
        const unsigned char *argument = (const unsigned char *)process_argv[index];
        size_t length = strlen(process_argv[index]);
        if (length > INT32_MAX) {
            sch_file_free_failures(sch_file_scope_release(NULL));
            exit(1);
        }
        int32_t *bytes = allocate_string_cells(length);
        bytes[0] = (int32_t)length;
        for (size_t i = 0; i < length; ++i)
            bytes[i + 1] = argument[i];
        process_bytes[index] = bytes;
    }
    return process_bytes[index];
}

int32_t *sch_string_create(int32_t bytes, int32_t scalars)
{
    int32_t *cells = allocate_string_cells((size_t)bytes);
    cells[0] = scalars;
    return cells;
}

static size_t scalar_width(int32_t head)
{
    return head < 0x80 ? 1 : head < 0xe0 ? 2 : head < 0xf0 ? 3 : 4;
}

const int32_t *sch_string_next_scalar(const int32_t **cursor)
{
    const int32_t *start = *cursor;
    size_t width = scalar_width(start[0]);
    *cursor = start + width;

    int32_t *cells = allocate_string_cells(width);
    cells[0] = 1;
    memcpy(cells + 1, start, width * sizeof(int32_t));
    return cells;
}

const int32_t *sch_string_scalar_from_bytes(uint32_t packed, int32_t width)
{
    int32_t *cells = allocate_string_cells((size_t)width);
    cells[0] = 1;
    for (int32_t i = width; i > 0; --i) {
        cells[i] = (int32_t)(packed & UINT8_MAX);
        packed >>= 8;
    }
    return cells;
}

static const int32_t *scalar_position(const int32_t *text, int32_t index)
{
    if (index < 0)
        index += text[0];
    if (index < 0 || index >= text[0])
        return NULL;
    const int32_t *cursor = text + 1;
    for (int32_t i = 0; i < index; ++i)
        cursor += scalar_width(cursor[0]);
    return cursor;
}

static int64_t slice_boundary(int64_t boundary, int64_t length)
{
    if (boundary < 0)
        boundary += length;
    if (boundary < 0)
        return 0;
    return boundary > length ? length : boundary;
}

struct sch_slice_plan {
    int64_t first;
    int64_t distance;
    int64_t stride;
    bool forward;
};

static struct sch_slice_plan slice_plan(int64_t length, int32_t start, int32_t end,
                                        int32_t step, bool has_start, bool has_end)
{
    bool forward = step > 0;
    int64_t first = has_start ? slice_boundary(start, length) : (forward ? 0 : length);
    int64_t last = has_end ? slice_boundary(end, length) : (forward ? length : 0);
    int64_t distance = forward ? last - first : first - last;
    if (distance < 0)
        distance += length;
    int64_t stride = forward ? (int64_t)step : -(int64_t)step;
    return (struct sch_slice_plan){first, step == 0 ? 0 : distance, stride, forward};
}

const struct sch_argument_view *sch_process_slice(const struct sch_argument_view *view,
                                                  int32_t start, int32_t end, int32_t step,
                                                  int32_t has_start, int32_t has_end)
{
    static const struct sch_argument_view empty = {0};
    struct sch_slice_plan plan = slice_plan(view->length, start, end, step, has_start, has_end);
    if (plan.distance == 0)
        return &empty;
    size_t count = (size_t)(1 + (plan.distance - 1) / plan.stride);
    struct sch_argument_slice *slice = allocate_list(count, view->has_values);

    int64_t position = plan.forward ? plan.first : plan.first - 1;
    for (size_t i = 0; i < count; ++i) {
        int64_t index = position % view->length;
        if (index < 0)
            index += view->length;
        if (view->has_values)
            slice->items[i] = view->items[index];
        else
            slice->items[i].index = argument_index(view, (int32_t)index);
        position += step;
    }
    return &slice->view;
}

const int32_t *sch_string_slice(const int32_t *text, int32_t start, int32_t end,
                                int32_t step, int32_t has_start, int32_t has_end)
{
    struct sch_slice_plan plan = slice_plan(text[0], start, end, step, has_start, has_end);
    if (plan.distance == 0) {
        int32_t *empty = allocate_string_cells(0);
        empty[0] = 0;
        return empty;
    }

    size_t size = core_string_byte_count(text);
    uint64_t max_bytes = (uint64_t)(1 + (plan.distance - 1) / plan.stride) * 4;
    int32_t *result = allocate_string_cells(max_bytes < size ? (size_t)max_bytes : size);
    result[0] = 0;
    int32_t *out = result + 1;
    const int32_t *begin = text + 1;
    const int32_t *limit = begin + size;
    const int32_t *cursor = begin;
    for (int64_t i = 0; i < plan.first; ++i)
        cursor += scalar_width(*cursor);

    int64_t until_next = 0;
    for (int64_t i = 0; i < plan.distance; ++i) {
        if (plan.forward) {
            if (cursor == limit)
                cursor = begin;
        } else {
            if (cursor == begin)
                cursor = limit;
            do {
                --cursor;
            } while ((*cursor & 0xc0) == 0x80);
        }

        size_t width = scalar_width(*cursor);
        if (until_next == 0) {
            memcpy(out, cursor, width * sizeof(*out));
            out += width;
            ++result[0];
            until_next = plan.stride;
        }
        --until_next;
        if (plan.forward)
            cursor += width;
    }
    return result;
}

void sch_string_scalar_at(const int32_t *text, int32_t index, struct sch_line_result *result)
{
    const int32_t *cursor = scalar_position(text, index);
    if (cursor == NULL) {
        *result = (struct sch_line_result){NULL, SCH_LINE_INDEX_ERROR, index, 0};
        return;
    }
    *result = (struct sch_line_result){sch_string_next_scalar(&cursor), SCH_LINE_VALUE, 0, 0};
}

void sch_string_replace_scalar(const int32_t **target, int32_t index, const int32_t *replacement,
                               struct sch_line_result *result)
{
    const int32_t *text = *target;
    const int32_t *cursor = scalar_position(text, index);
    if (cursor == NULL) {
        *result = (struct sch_line_result){NULL, SCH_LINE_INDEX_ERROR, index, 0};
        return;
    }
    int64_t length = (int64_t)text[0] - 1 + replacement[0];
    size_t old_size = core_string_byte_count(text);
    size_t width = scalar_width(cursor[0]);
    size_t prefix = (size_t)(cursor - (text + 1));
    size_t suffix = old_size - prefix - width;
    size_t replacement_size = core_string_byte_count(replacement);
    if (length > INT32_MAX || replacement_size > SIZE_MAX - (old_size - width)) {
        sch_file_free_failures(sch_file_scope_release(NULL));
        exit(1);
    }
    int32_t *cells = allocate_string_cells(prefix + replacement_size + suffix);
    cells[0] = (int32_t)length;
    memcpy(cells + 1, text + 1, prefix * sizeof(int32_t));
    memcpy(cells + 1 + prefix, replacement + 1, replacement_size * sizeof(int32_t));
    memcpy(cells + 1 + prefix + replacement_size, cursor + width, suffix * sizeof(int32_t));
    *target = cells;
    *result = (struct sch_line_result){replacement, SCH_LINE_VALUE, 0, 0};
}

static size_t utf8_width(const uint8_t *bytes, size_t available)
{
    uint8_t head = bytes[0];
    if (head < 0x80) return 1;
    size_t width;
    if (head >= 0xc2 && head <= 0xdf) width = 2;
    else if (head >= 0xe0 && head <= 0xef) width = 3;
    else if (head >= 0xf0 && head <= 0xf4) width = 4;
    else return 0;
    if (available < width) return 0;
    for (size_t index = 1; index < width; ++index) {
        if (bytes[index] < 0x80 || bytes[index] > 0xbf) return 0;
    }
    if ((head == 0xe0 && bytes[1] < 0xa0) || (head == 0xed && bytes[1] >= 0xa0) ||
        (head == 0xf0 && bytes[1] < 0x90) || (head == 0xf4 && bytes[1] > 0x8f)) return 0;
    return width;
}

static size_t utf8_prefix(const uint8_t *bytes, size_t size, size_t *count)
{
    size_t offset = 0;
    *count = 0;
    while (offset < size) {
        size_t width = utf8_width(bytes + offset, size - offset);
        if (width == 0)
            break;
        offset += width;
        ++*count;
    }
    return offset;
}

static struct sch_line_result process_string_result;
static bool process_strings_checked;
static const int32_t **process_strings;

static void free_process_strings(void)
{
    free(process_strings);
}

void sch_process_string_arguments(struct sch_line_result *result)
{
    if (!process_strings_checked) {
        const struct sch_argument_view *view = sch_process_arguments(1);
        process_string_result.text = view;
        if (view->length > 0) {
            process_strings = calloc((size_t)view->length, sizeof(*process_strings));
            if (process_strings == NULL || atexit(free_process_strings) != 0) {
                free(process_strings);
                sch_file_free_failures(sch_file_scope_release(NULL));
                exit(1);
            }
        }
        for (int32_t i = 0; i < view->length; ++i) {
            const char *argument = process_argv[i + view->offset];
            size_t size = strlen(argument);
            size_t count;
            size_t offset = utf8_prefix((const uint8_t *)argument, size, &count);
            if (offset < size) {
                process_string_result = (struct sch_line_result){NULL, SCH_LINE_INVALID_UTF8, i, offset};
                break;
            }
            if (size > INT32_MAX) {
                sch_file_free_failures(sch_file_scope_release(NULL));
                exit(1);
            }
            int32_t *text = allocate_string_cells(size);
            text[0] = (int32_t)count;
            for (size_t b = 0; b < size; ++b)
                text[b + 1] = (uint8_t)argument[b];
            process_strings[i] = text;
        }
        process_strings_checked = true;
    }
    *result = process_string_result;
}

const int32_t *sch_process_string_argument_at(const struct sch_argument_view *view, int32_t index)
{
    if (view->has_values)
        return view->items[index].value;
    return process_strings[argument_index(view, index) - 1];
}

static int32_t normalized_list_index(int32_t index, int32_t length)
{
    int32_t position = index % length;
    return position < 0 ? position + length : position;
}

static bool replace_list_cell(const struct sch_argument_view **target, int32_t index,
                              union sch_list_cell value, bool string_elements)
{
    const struct sch_argument_view *view = *target;
    if (view->length == 0)
        return false;

    struct sch_argument_slice *replacement = allocate_list((size_t)view->length, true);
    if (view->has_values) {
        memcpy(replacement->items, view->items, (size_t)view->length * sizeof(*replacement->items));
    } else {
        for (int32_t i = 0; i < view->length; ++i) {
            replacement->items[i].value = string_elements ? sch_process_string_argument_at(view, i)
                                                           : sch_process_argument_at(view, i);
        }
    }
    replacement->items[normalized_list_index(index, view->length)] = value;
    *target = &replacement->view;
    return true;
}

void sch_integer_list_replace(const struct sch_argument_view **target, int32_t index, int32_t value,
                              struct sch_line_result *result)
{
    bool stored = replace_list_cell(target, index, (union sch_list_cell){.integer = value}, false);
    *result = stored ? (struct sch_line_result){NULL, SCH_LINE_VALUE, value, 0}
                     : (struct sch_line_result){NULL, SCH_LINE_EMPTY_LIST_ERROR, 0, 0};
}

void sch_pointer_list_replace(const struct sch_argument_view **target, int32_t index,
                              const void *value, int32_t string_elements, struct sch_line_result *result)
{
    bool stored = replace_list_cell(target, index, (union sch_list_cell){.value = value}, string_elements != 0);
    *result = stored ? (struct sch_line_result){value, SCH_LINE_VALUE, 0, 0}
                     : (struct sch_line_result){NULL, SCH_LINE_EMPTY_LIST_ERROR, 0, 0};
}

void sch_nested_list_replace(const struct sch_argument_view **target, int32_t index,
                             const struct sch_argument_view *value, struct sch_line_result *result)
{
    sch_pointer_list_replace(target, index, value, 0, result);
}

void sch_process_index(const struct sch_argument_view *view, int32_t index, int32_t element_kind,
                       struct sch_line_result *result)
{
    if (view->length == 0) {
        *result = (struct sch_line_result){NULL, SCH_LINE_EMPTY_LIST_ERROR, 0, 0};
        return;
    }
    index = normalized_list_index(index, view->length);
    if (element_kind == 2) {
        *result = (struct sch_line_result){NULL, SCH_LINE_VALUE, sch_integer_list_at(view, index), 0};
        return;
    }
    const int32_t *value = element_kind == 1 ? sch_process_string_argument_at(view, index)
                                   : sch_process_argument_at(view, index);
    *result = (struct sch_line_result){value, SCH_LINE_VALUE, 0, 0};
}

void sch_file_input_core_line(int descriptor, struct sch_line_result *result)
{
    static const int32_t empty[] = {0};
    *result = (struct sch_line_result){0};
    uint8_t *bytes = NULL;
    size_t size = 0;
    size_t capacity = 0;
    int error = 0;
    for (;;) {
        int byte;
        error = sch_file_read_byte(descriptor, &byte);
        if (error != 0 || byte < 0) break;
        if (size == capacity) {
            if (capacity > SIZE_MAX / 2) {
                error = EOVERFLOW;
                break;
            }
            capacity = capacity == 0 ? 256 : capacity * 2;
            uint8_t *grown = realloc(bytes, capacity);
            if (grown == NULL) {
                error = ENOMEM;
                break;
            }
            bytes = grown;
        }
        bytes[size++] = (uint8_t)byte;
        if (byte == '\n') break;
    }
    if (error != 0) {
        *result = (struct sch_line_result){NULL, SCH_LINE_READ_ERROR, error, size};
    } else if (size == 0) {
        result->text = empty;
    } else {
        size_t count;
        size_t offset = utf8_prefix(bytes, size, &count);
        if (offset < size) {
            *result = (struct sch_line_result){NULL, SCH_LINE_INVALID_UTF8, -1, offset};
        } else if (count > INT32_MAX ||
                   size > (SIZE_MAX - sizeof(struct sch_input_string)) / sizeof(int32_t) - 1) {
            *result = (struct sch_line_result){NULL, SCH_LINE_READ_ERROR, EOVERFLOW, size};
        } else {
            struct sch_input_string *line = malloc(sizeof *line + (size + 1) * sizeof(int32_t));
            if (line == NULL || (!input_cleanup_registered && atexit(free_input_strings) != 0)) {
                free(line);
                *result = (struct sch_line_result){NULL, SCH_LINE_READ_ERROR, ENOMEM, size};
            } else {
                input_cleanup_registered = 1;
                line->next = input_strings;
                input_strings = line;
                line->cells[0] = (int32_t)count;
                for (size_t index = 0; index < size; ++index) {
                    line->cells[index + 1] = bytes[index];
                }
                result->text = line->cells;
            }
        }
    }
    free(bytes);
}

struct sch_file_owner *sch_file_scope_release(struct sch_file_owner *mark)
{
    struct sch_file_owner *failures = NULL;
    struct sch_file_owner **tail = &failures;
    while (owners != mark) {
        struct sch_file_owner *owner = owners;
        owners = owner->next;
        owner->close_error = sch_file_close(owner->descriptor);
        if (owner->close_error == 0) {
            free(owner);
        } else {
            *tail = owner;
            tail = &owner->next;
        }
    }
    *tail = NULL;
    return failures;
}

void sch_file_free_failures(struct sch_file_owner *failures)
{
    while (failures != NULL) {
        struct sch_file_owner *next = failures->next;
        free(failures);
        failures = next;
    }
}

/* Propagated error values are immutable and can be stored or copied by Core.
 * Keep their backing lists alive until process shutdown. */
static struct sch_file_owner *retained_failures;

static void free_retained_failures(void)
{
    while (retained_failures != NULL) {
        struct sch_file_owner *next = retained_failures->retained_next;
        sch_file_free_failures(retained_failures);
        retained_failures = next;
    }
}

void sch_file_retain_failures(struct sch_file_owner *failures)
{
    static int registered;
    if (failures == NULL) {
        return;
    }
    if (!registered) {
        if (atexit(free_retained_failures) != 0) {
            sch_file_free_failures(failures);
            sch_file_free_failures(sch_file_scope_release(NULL));
            exit(1);
        }
        registered = 1;
    }
    failures->retained_next = retained_failures;
    retained_failures = failures;
}

int sch_file_failure_count(const struct sch_file_owner *failures)
{
    int count = 0;
    for (; failures != NULL; failures = failures->next) {
        ++count;
    }
    return count;
}

const struct sch_file_owner *sch_file_failure_next(const struct sch_file_owner *failure)
{
    return failure->next;
}

int sch_file_failure_code_at(const struct sch_file_owner *failures, int index)
{
    while (index > 0 && failures != NULL) {
        failures = failures->next;
        --index;
    }
    if (index < 0 || failures == NULL) {
        sch_file_free_failures(sch_file_scope_release(NULL));
        exit(1);
    }
    return failures->close_error;
}
