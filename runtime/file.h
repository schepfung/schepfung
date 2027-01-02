#ifndef SCHEPFUNG_RUNTIME_FILE_H
#define SCHEPFUNG_RUNTIME_FILE_H

#include <stddef.h>
#include <stdint.h>

enum sch_file_access {
    SCH_FILE_READ,
    SCH_FILE_WRITE,
    SCH_FILE_READ_WRITE
};

enum sch_file_existence {
    SCH_FILE_OPEN_EXISTING,
    SCH_FILE_CREATE_IF_MISSING,
    SCH_FILE_CREATE_NEW
};

enum sch_file_write_mode {
    SCH_FILE_OVERWRITE_FROM_START,
    SCH_FILE_TRUNCATE,
    SCH_FILE_APPEND
};

/* Calls return zero on success or a host errno on failure.
 * Output parameters are written only on success. */
int sch_file_open(const char *path, enum sch_file_access access,
                  enum sch_file_existence existence, enum sch_file_write_mode mode,
                  int *descriptor);
int sch_file_open_path(const char *path, size_t length, enum sch_file_access access,
                       enum sch_file_existence existence, enum sch_file_write_mode mode,
                       int *descriptor);
int sch_file_read_byte(int descriptor, int *byte_or_eof);
int sch_file_write_byte(int descriptor, uint8_t byte);
int sch_file_close(int descriptor);

/* Opaque stack markers and close-failure chains for generated Core code. */
struct sch_file_owner;
struct sch_file_owner *sch_file_scope_mark(void);
int sch_file_open_error_reason(int code);
int sch_file_open_core_string(const int32_t *text, int access, int existence, int mode);
int sch_file_write_core_byte(int descriptor, int byte);
int sch_file_print_core_text(int descriptor, const int32_t *text, int newline);
int sch_file_print_core_integer(int descriptor, int32_t value, int newline);
int sch_file_print_core_line(int descriptor, const int32_t *text);
int sch_file_print_core_integer_line(int descriptor, int32_t value);

/* Shared result layout for inputLine and code-point indexing. */
enum sch_line_status {
    SCH_LINE_VALUE,
    SCH_LINE_READ_ERROR,
    SCH_LINE_INVALID_UTF8,
    SCH_LINE_INDEX_ERROR,
    SCH_LINE_EMPTY_LIST_ERROR
};

struct sch_line_result {
    const void *text;
    int32_t status;
    int32_t code;
    uint64_t offset;
};

struct sch_argument_view;
struct sch_argument_view *sch_list_create(int32_t count);
void sch_integer_list_initialize(struct sch_argument_view *view, int32_t index, int32_t value);
int32_t sch_integer_list_at(const struct sch_argument_view *view, int32_t index);
void sch_text_list_initialize(struct sch_argument_view *view, int32_t index, const int32_t *value);
void sch_process_init(int32_t argc, char **argv);
const struct sch_argument_view *sch_process_arguments(int32_t skip_name);
const struct sch_argument_view *sch_process_slice(const struct sch_argument_view *view,
                                                  int32_t start, int32_t end, int32_t step,
                                                  int32_t has_start, int32_t has_end);
void sch_integer_list_replace(const struct sch_argument_view **target, int32_t index, int32_t value,
                              struct sch_line_result *result);
void sch_pointer_list_replace(const struct sch_argument_view **target, int32_t index,
                              const void *value, int32_t string_elements, struct sch_line_result *result);
void sch_nested_list_replace(const struct sch_argument_view **target, int32_t index,
                             const struct sch_argument_view *value, struct sch_line_result *result);
void sch_process_index(const struct sch_argument_view *view, int32_t index, int32_t element_kind,
                       struct sch_line_result *result);
void sch_process_string_arguments(struct sch_line_result *result);
const int32_t *sch_process_string_argument_at(const struct sch_argument_view *view, int32_t index);
const int32_t *sch_process_argument_at(const struct sch_argument_view *view, int32_t index);

int32_t *sch_string_create(int32_t bytes, int32_t scalars);
const int32_t *sch_string_next_scalar(const int32_t **cursor);
const int32_t *sch_string_scalar_from_bytes(uint32_t packed, int32_t width);
const int32_t *sch_string_slice(const int32_t *text, int32_t start, int32_t end,
                                int32_t step, int32_t has_start, int32_t has_end);
void sch_string_scalar_at(const int32_t *text, int32_t index, struct sch_line_result *result);
void sch_string_replace_scalar(const int32_t **target, int32_t index, const int32_t *replacement,
                               struct sch_line_result *result);
void sch_file_input_core_line(int descriptor, struct sch_line_result *result);
struct sch_file_owner *sch_file_scope_release(struct sch_file_owner *mark);
void sch_file_free_failures(struct sch_file_owner *failures);
void sch_file_retain_failures(struct sch_file_owner *failures);
int sch_file_failure_count(const struct sch_file_owner *failures);
const struct sch_file_owner *sch_file_failure_next(const struct sch_file_owner *failure);
int sch_file_failure_code_at(const struct sch_file_owner *failures, int index);

#endif
