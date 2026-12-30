#define PY_SSIZE_T_CLEAN
#include <Python.h>

typedef struct TSLanguage TSLanguage;
const TSLanguage *tree_sitter_blood(void);

static PyObject *language(PyObject *self, PyObject *args) {
    return PyCapsule_New((void *)tree_sitter_blood(), "tree_sitter.Language", NULL);
}

static PyMethodDef methods[] = {
    {"language", language, METH_NOARGS, "Return the pinned Blood grammar."},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "codecompass_blood_grammar", NULL, -1, methods
};

PyMODINIT_FUNC PyInit_codecompass_blood_grammar(void) {
    PyObject *result = PyModule_Create(&module);
    if (result && PyModule_AddStringConstant(result, "revision", BLOOD_REVISION) < 0) {
        Py_DECREF(result);
        return NULL;
    }
    return result;
}
